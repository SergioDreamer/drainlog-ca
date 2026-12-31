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
drainlog report --db URL --format html [--values all|main|latest]   # DIR/report-<as-of>.html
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

### Interactive HTML report

`drainlog report --format html` writes `report-<as-of>.html`: one self-contained page that opens
from disk in a browser and loads nothing from the network. It is built from the same marts with
the same as-of rule, and two runs produce identical bytes. Unlike the Markdown report it covers
every captured version, each compared with the one captured before it:

- **Overview:** what changed in the selected comparison, a table of all comparisons, the sizes
  of the changes, and the changes by place and virus measure.
- **All changes:** every changed value with its old and new value and how far it moved; filters
  by province, level, place, measure, value, direction and size; pages; a detail panel; a CSV
  download of the filtered rows with the attribution block on top.
- **Coverage and missing weeks:** which weeks each series has in the latest version, and the rows
  that disappeared between versions, with weeks in a row combined into one line.
- **Method and attribution:** freshness, method and limits, the captured versions with the start
  of their SHA-256, and the attribution block.

The page counts the size of a change from the old value: `(new - old) / |old|`, so 10 to 25
reads `+150% (2.5×)`. The marts and the Markdown report use `|new - old| / max(|old|, |new|)`,
which never exceeds 100%; the groups (above 1%, smaller) come from the marts. The page names `min`
and `max` "lowest on record" and "highest on record", after PHAC's
[data dictionary](https://health-infobase.canada.ca/src/data/covidLive/wastewater/covid19-wastewater-data-dictionary-en.csv).

`--values` sets which old and new values the file holds. Counts are always complete, and values
at or below the noise threshold are counted, never listed.

| `--values` | The file holds | Size on the local data (16 comparisons) |
| :--------- | :------------- | :-------------------------------------- |
| `all` (default) | every changed value of every comparison | 7.7 MB (1.0 MB gzipped) |
| `main` | weekly averages that changed by more than 1% | 1.7 MB (0.5 MB gzipped) |
| `latest` | every changed value of the latest comparison; counts for the older ones | 0.2 MB |

Opening the file with `?selftest=1` added to its address runs the page's own check: it compares
what the page lists with the counts it was given and prints PASS or FAIL lines. The HTML report
is written to `reports/local/` and is not committed.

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
