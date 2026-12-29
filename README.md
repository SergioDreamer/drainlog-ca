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
drainlog profile FILE...
```

The store holds the raw files and the fetch log; the PostgreSQL `raw` schema (`snapshots`, `captures`, `aggregate_rows`, `trend_rows`) can be rebuilt from it. In containers, join the `drainlog_default` network and use host `postgres`.

The code in this repository is licensed under the [Apache License 2.0](LICENSE). PHAC data and
snapshots are not part of this repository and are not covered by the code licence; their terms are in
[DATA_LICENSE.md](DATA_LICENSE.md).
