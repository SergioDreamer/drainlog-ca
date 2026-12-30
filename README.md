# drainlog-ca

Snapshots PHAC National Wastewater Monitoring of Pathogens CSVs, profiles them and loads them into PostgreSQL to detect observed changes to published records and stale or missing data. See [docs/](docs/).

## Develop

Requires Docker. Tests and lint run inside the image (Python 3.14.11).

```sh
make lint test   # lint and tests in the container (test starts PostgreSQL)
make test-integration   # acceptance checks; needs the local captures in data/
make up          # local PostgreSQL 18
make down
make lock        # refresh uv.lock after editing pyproject.toml (needs uv)
```

## Image

CI builds the runtime image for every push to `main` and, after lint, tests and the DAG tests
pass, pushes it to the GitHub container registry tagged with the commit. Pull requests never
push. The image holds the code only: no PHAC data and no secrets (the one password in it is the
throwaway development default in `dbt/profiles.yml`). The package is public, so no login is
needed:

```sh
docker pull --platform linux/amd64 ghcr.io/sergiodreamer/drainlog-ca:<commit sha>
```

The image is built for linux/amd64 only.

## Models (dbt)

`dbt/` builds the analytics layer on the immutable `raw` schema; it never writes to `raw`.

- `staging.stg_aggregate` and `staging.stg_trend`: trimmed rows with numbers normalised (views).
- `marts.versions`: neighbouring version pairs with added, missing, revised and unchanged counts.
- `marts.revisions`: one row per key, pair and changed field, with the relative difference and a tier.
- `marts.row_status`: keys that appeared or disappeared between two versions.
- `marts.gaps`: missing weeks that are interior to a series, not its start or end.
- `marts.current` and `marts.history`: the latest version, and every row with its capture span.

```sh
make dbt        # dbt build against the compose database; load captures first
```

A version is one distinct published content, not one download: repeated captures of identical
bytes collapse into one version, and a reversion (A, B, A) is a new version. Tiers and the other
rules are in `docs/03-v1-plan.md`; model and column descriptions are in `dbt/models/**/*.yml`.

## Use

```sh
drainlog fetch --store STORE                 # download both CSVs
drainlog import-wayback DIR --store STORE    # DIR/{aggregate,trend}/YYYYMMDDHHMMSS.csv
drainlog import-index INDEX --base DIR --store STORE   # JSON lines: path, dataset, source, captured_at, note
drainlog load --store STORE --db URL         # or DRAINLOG_DB_URL
drainlog report --db URL [--as-of YYYY-MM-DD] [--out DIR]   # DIR/report-<as-of>.md
drainlog captures --db URL [--dataset aggregate|trend]      # capture listing
drainlog profile FILE...
```

The store holds the raw files and the fetch log; the PostgreSQL `raw` schema (`snapshots`, `captures`, `aggregate_rows`, `trend_rows`) can be rebuilt from it. In containers, join the `drainlog_default` network and use host `postgres`.

## Report

`drainlog report` writes a deterministic Markdown data-quality report from the dbt marts. The
file name uses the data as-of date, not the wall-clock date: `--as-of` defaults to the UTC date
of the latest capture, and only captures before the end of that day are used. Two runs against
the same database and date produce identical bytes. The default output directory is
`reports/local/`, which is gitignored; pass `--out reports` to write a publishable report.

The detailed findings compare the latest aggregate version pair. Disappeared-key and gap counts
cover all pairs, and the note-tier table covers the latest pair. Trend stays staging only. The
report publishes counts and selected old/new values under G1 scopes (a) and (b), carries the
attribution block, and does not reproduce raw files or full rows. `drainlog captures` prints the
capture manifest in a fixed-width table: aggregate captures show their version number, trend
captures show `yes` or `no` for whether the capture started a new version.

The first published report is [reports/report-2026-12-29.md](reports/report-2026-12-29.md).

## Daily run (Airflow)

`airflow/dags/drainlog_daily.py` runs `fetch → load → dbt build → report` every day at 07:17 UTC
on Airflow 3.4.1 in Docker Compose. Each step is a short-lived container of the project image,
started through the Docker socket; Airflow holds no project code. This setup is for local
development only: the scheduler can start containers on the host and the logins are throwaway.

```sh
make airflow-up        # build the image, start PostgreSQL and Airflow
make airflow-seed      # optional: copy data/store into the store volume, so backfills have history
make airflow-test      # DAG import and shape tests, inside the Airflow image
make airflow-reports   # copy the reports the DAG wrote into reports/local/
make airflow-down      # stop; the named volumes are kept
```

The web interface is http://127.0.0.1:8080 (login `airflow` / `airflow`). The DAG starts paused;
unpausing it starts one run for the most recent 07:17 slot.

```sh
AF="docker compose -f docker-compose.yml -f docker-compose.airflow.yml exec airflow-scheduler airflow"
$AF dags unpause drainlog_daily
$AF dags trigger drainlog_daily
$AF backfill create --dag-id drainlog_daily --from-date 2026-12-19 --to-date 2026-12-22
```

A run for an earlier UTC day (a backfill, or a run whose logical date is before the day it
starts) skips `fetch`, because history cannot be downloaded, and writes the report as of that
day. `--to-date` is read as midnight, so the example creates runs for 19, 20 and 21 December.
Steps that use the database share a one-slot pool, so the runs of a backfill take turns. A failed
step is retried twice, five minutes apart. The store and the reports are named volumes
(`drainlog_store`, `drainlog_reports`); Airflow's metadata is a separate `airflow` database on
the same PostgreSQL server.

The code in this repository is licensed under the [Apache License 2.0](LICENSE). PHAC data and
snapshots are not part of this repository and are not covered by the code licence; their terms are in
[DATA_LICENSE.md](DATA_LICENSE.md).
