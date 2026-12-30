"""T3 acceptance: the Airflow DAG imports cleanly and has the agreed shape.

Airflow is not a dependency of the project image, so these tests are skipped there and run
inside the Airflow image instead (`make airflow-test`). They are written with unittest because
that image does not ship pytest; pytest still collects them.
"""

import importlib.util
import os
import unittest
from datetime import UTC, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace

DAGS_DIR = Path(
    os.environ.get("DRAINLOG_DAGS_DIR", Path(__file__).resolve().parents[1] / "airflow" / "dags")
)


def airflow_available() -> bool:
    # A bare `import airflow` is not enough: the repository's own `airflow/` directory would
    # satisfy it as an empty namespace package.
    try:
        return importlib.util.find_spec("airflow.sdk") is not None
    except (ImportError, ValueError):
        return False


def load_dag_module():
    spec = importlib.util.spec_from_file_location("drainlog_daily", DAGS_DIR / "drainlog_daily.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@unittest.skipUnless(airflow_available(), "needs Airflow (run `make airflow-test`)")
class DagShapeTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from airflow.dag_processing.dagbag import DagBag

        cls.bag = DagBag(dag_folder=str(DAGS_DIR))
        cls.dag = cls.bag.dags.get("drainlog_daily")

    def test_dag_folder_imports_without_errors(self):
        self.assertEqual(self.bag.import_errors, {})
        self.assertEqual(sorted(self.bag.dags), ["drainlog_daily"])

    def test_schedule_and_run_limits(self):
        self.assertEqual(self.dag.schedule, "17 7 * * *")
        self.assertEqual(str(self.dag.timetable.timezone), "UTC")
        self.assertFalse(self.dag.catchup)
        self.assertEqual(self.dag.max_active_runs, 1)

    def test_steps_run_in_one_chain(self):
        order = ["live_run", "fetch", "load", "dbt_build", "report"]
        self.assertEqual(sorted(self.dag.task_ids), sorted(order))
        for upstream, downstream in zip(order, order[1:], strict=False):
            self.assertEqual(self.dag.get_task(downstream).upstream_task_ids, {upstream})

    def test_every_step_retries_twice_with_a_delay(self):
        for step in self.dag.tasks:
            self.assertEqual(step.retries, 2, step.task_id)
            self.assertGreater(step.retry_delay, timedelta(0), step.task_id)

    def test_steps_use_the_project_image_from_the_run_parameter(self):
        for task_id in ("fetch", "load", "dbt_build", "report"):
            step = self.dag.get_task(task_id)
            self.assertEqual(type(step).__name__, "DockerOperator", task_id)
            self.assertEqual(step.image, "{{ params.image }}", task_id)
        self.assertEqual(self.dag.params["image"], "drainlog:dev")

    def test_database_steps_share_the_one_slot_pool(self):
        for task_id in ("load", "dbt_build", "report"):
            self.assertEqual(self.dag.get_task(task_id).pool, "drainlog_db", task_id)
        self.assertEqual(self.dag.get_task("fetch").pool, "default_pool")

    def test_load_still_runs_after_a_skipped_fetch(self):
        self.assertEqual(self.dag.get_task("load").trigger_rule.value, "none_failed")
        # The check may skip `fetch` only. Without this flag it would skip every later
        # step of a past run as well.
        self.assertFalse(self.dag.get_task("live_run").ignore_downstream_trigger_rules)
        self.assertEqual(self.dag.get_task("dbt_build").entrypoint, ["dbt"])


@unittest.skipUnless(airflow_available(), "needs Airflow (run `make airflow-test`)")
class PastRunRuleTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.module = load_dag_module()

    def run_of(self, logical, started, run_type="scheduled"):
        return SimpleNamespace(logical_date=logical, start_date=started, run_type=run_type)

    def fetches(self, run) -> bool:
        """What the `live_run` task itself returns: True lets `fetch` run."""
        return self.module.dag.get_task("live_run").python_callable(dag_run=run)

    def test_same_utc_day_is_live(self):
        run = self.run_of(
            datetime(2026, 12, 29, 7, 17, tzinfo=UTC), datetime(2026, 12, 29, 7, 18, tzinfo=UTC)
        )
        self.assertIsNone(self.module.as_of_date(run))
        self.assertEqual(self.module.as_of_args(run), "")
        self.assertTrue(self.fetches(run))

    def test_manual_run_without_a_logical_date_is_live(self):
        run = self.run_of(None, datetime(2026, 12, 29, 7, 18, tzinfo=UTC), "manual")
        self.assertEqual(self.module.as_of_args(run), "")

    def test_earlier_logical_date_is_past(self):
        run = self.run_of(
            datetime(2026, 12, 17, 7, 17, tzinfo=UTC), datetime(2026, 12, 29, 9, 0, tzinfo=UTC)
        )
        self.assertEqual(self.module.as_of_args(run), " --as-of 2026-12-17")
        self.assertFalse(self.fetches(run))

    def test_backfill_is_past_even_for_today(self):
        now = datetime(2026, 12, 29, 9, 0, tzinfo=UTC)
        run = self.run_of(datetime(2026, 12, 29, 7, 17, tzinfo=UTC), now, "backfill")
        self.assertEqual(self.module.as_of_args(run), " --as-of 2026-12-29")
        self.assertFalse(self.fetches(run))

    def test_the_day_boundary_is_utc(self):
        # 23:30 in Toronto on the 28th is already the 29th in UTC: same UTC day, so live.
        toronto = datetime.fromisoformat("2026-12-28T23:30:00-05:00")
        run = self.run_of(toronto, datetime(2026, 12, 29, 4, 31, tzinfo=UTC))
        self.assertIsNone(self.module.as_of_date(run))

    def test_dbt_connection_comes_from_the_database_url(self):
        env = self.module.dbt_environment("postgresql://u:p@db.example:6543/name")
        self.assertEqual(
            env,
            {
                "DBT_PGHOST": "db.example",
                "DBT_PGPORT": "6543",
                "DBT_PGUSER": "u",
                "DBT_PGPASSWORD": "p",
                "DBT_PGDATABASE": "name",
            },
        )


if __name__ == "__main__":
    unittest.main()
