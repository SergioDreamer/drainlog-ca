"""drainlog_daily: fetch -> load -> dbt build -> report.

Every step runs the project image (the one CI builds) as a short-lived container, started
through the Docker socket with DockerOperator. Airflow only decides when a step runs, in what
order and how often it is retried; it never imports project code. The same four steps map to
Kubernetes pods in V2.

A run for an earlier day (a backfill, or a manual run with a past logical date) cannot download
that day's files, so it skips `fetch` and writes the report as of that day.

Settings come from environment variables set in docker-compose.airflow.yml. The defaults match
docker-compose.yml: a loopback-only development database with a throwaway password.
"""

import os
from datetime import UTC, date, datetime, timedelta
from urllib.parse import urlsplit

from airflow.providers.docker.operators.docker import DockerOperator
from airflow.sdk import DAG, Param, task
from docker.types import Mount

IMAGE = os.environ.get("DRAINLOG_IMAGE", "drainlog:dev")
NETWORK = os.environ.get("DRAINLOG_NETWORK", "drainlog_default")
STORE_VOLUME = os.environ.get("DRAINLOG_STORE_VOLUME", "drainlog_store")
REPORTS_VOLUME = os.environ.get("DRAINLOG_REPORTS_VOLUME", "drainlog_reports")
DB_URL = os.environ.get(
    "DRAINLOG_DB_URL", "postgresql://drainlog:drainlog-dev@postgres:5432/drainlog"
)
# Steps that read or write the database share a one-slot pool, so two runs never overlap there.
# A backfill starts several runs at once and is not held back by `max_active_runs`.
DB_POOL = os.environ.get("DRAINLOG_DB_POOL", "drainlog_db")
RETRY_DELAY = timedelta(seconds=int(os.environ.get("DRAINLOG_RETRY_DELAY_SECONDS", "300")))

STORE_MOUNT = Mount(source=STORE_VOLUME, target="/store", type="volume")
REPORTS_MOUNT = Mount(source=REPORTS_VOLUME, target="/reports", type="volume")


def is_past_run(logical_date: datetime | None, started_at: datetime | None, run_type) -> bool:
    """True when the run stands for an earlier UTC day than the day it actually runs on."""
    if getattr(run_type, "value", run_type) == "backfill":
        return True
    if logical_date is None or started_at is None:
        return False
    return logical_date.astimezone(UTC).date() < started_at.astimezone(UTC).date()


def as_of_date(dag_run) -> date | None:
    """The report date for a past run; None lets the report use the latest capture date."""
    if is_past_run(dag_run.logical_date, dag_run.start_date, dag_run.run_type):
        return dag_run.logical_date.astimezone(UTC).date()
    return None


def as_of_args(dag_run) -> str:
    """The extra `drainlog report` arguments for this run (empty for a live run)."""
    day = as_of_date(dag_run)
    return f" --as-of {day.isoformat()}" if day else ""


def dbt_environment(db_url: str) -> dict[str, str]:
    """dbt reads its connection from DBT_PG* variables; derive them from the one database URL."""
    parts = urlsplit(db_url)
    return {
        "DBT_PGHOST": parts.hostname or "postgres",
        "DBT_PGPORT": str(parts.port or 5432),
        "DBT_PGUSER": parts.username or "",
        "DBT_PGPASSWORD": parts.password or "",
        "DBT_PGDATABASE": parts.path.lstrip("/"),
    }


def drainlog_step(task_id: str, command: str, **kwargs) -> DockerOperator:
    """One pipeline step: the project image, on the compose network, removed when it ends."""
    environment = {"DRAINLOG_DB_URL": DB_URL, **kwargs.pop("environment", {})}
    return DockerOperator(
        task_id=task_id,
        image="{{ params.image }}",
        command=command,
        environment=environment,
        docker_url="unix://var/run/docker.sock",
        network_mode=NETWORK,
        auto_remove="force",
        # Airflow's own temporary directory is not visible to the Docker host; do not mount it.
        mount_tmp_dir=False,
        **kwargs,
    )


with DAG(
    dag_id="drainlog_daily",
    description="Fetch the PHAC CSVs, load them, build the dbt models and write the report.",
    schedule="17 7 * * *",  # 07:17 UTC every day
    start_date=datetime(2026, 12, 1, tzinfo=UTC),
    catchup=False,
    max_active_runs=1,
    default_args={"retries": 2, "retry_delay": RETRY_DELAY},
    params={
        "image": Param(IMAGE, type="string", description="Project image that runs every step."),
    },
    user_defined_macros={"as_of_args": as_of_args},
    tags=["drainlog"],
) as dag:

    @task.short_circuit(ignore_downstream_trigger_rules=False)
    def live_run(dag_run=None) -> bool:
        """False for a past run, which skips `fetch` only; the later steps still run."""
        return as_of_date(dag_run) is None

    fetch = drainlog_step("fetch", "fetch --store /store", mounts=[STORE_MOUNT])
    load = drainlog_step(
        "load",
        "load --store /store",
        mounts=[STORE_MOUNT],
        pool=DB_POOL,
        # Run after a skipped `fetch` as well, but never after a failed one.
        trigger_rule="none_failed",
    )
    dbt_build = drainlog_step(
        "dbt_build",
        "build --project-dir /app/dbt",
        entrypoint=["dbt"],
        environment=dbt_environment(DB_URL),
        pool=DB_POOL,
    )
    report = drainlog_step(
        "report",
        "report --out /reports{{ as_of_args(dag_run) }}",
        mounts=[REPORTS_MOUNT],
        pool=DB_POOL,
    )

    live_run() >> fetch >> load >> dbt_build >> report
