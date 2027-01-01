# Operating guide

Every command, and how to set up daily runs, collection and publishing. For a first run, start with
[the README](../../README.md#run-it-yourself).

## Commands

```sh
drainlog fetch --store STORE                 # download both files
drainlog import-wayback DIR --store STORE    # DIR/{aggregate,trend}/YYYYMMDDHHMMSS.csv
drainlog import-index INDEX --base DIR --store STORE   # JSON lines: path, dataset, source, captured_at, note
drainlog load --store STORE --db URL         # or set DRAINLOG_DB_URL
drainlog captures --db URL [--dataset aggregate|trend]   # list what is loaded
drainlog report --db URL [--as-of YYYY-MM-DD] [--out DIR] [--format md|html] \
                [--values all|main|latest]
drainlog profile FILE...                     # describe a CSV file
drainlog fetch-metadata --log FILE           # fetch, log metadata only, discard the files
drainlog check-fresh --log FILE [--max-age-hours 60]   # exit 1 if the last success is older
```

Run `make dbt` after `load` and before `report`. In containers, join the `drainlog_default` network
and use the host name `postgres`.

`captures` shows a version number for the aggregate file. For the trend file it shows `yes` or `no`:
whether the capture brought new content.

## Reports

Both formats use only captures up to the end of the `--as-of` day in UTC. The default is the day of
the latest capture. Files go to `reports/local/`, which Git ignores, unless you set `--out`.

**HTML** (`--format html`) is the main report: one file that opens from disk and loads nothing from
the network. It covers every version, each compared with the one before it. `min` and `max` are shown
as "lowest on record" and "highest on record", after PHAC's
[data dictionary](https://health-infobase.canada.ca/src/data/covidLive/wastewater/covid19-wastewater-data-dictionary-en.csv).

`--values` sets which old and new values the HTML file holds. Counts are always complete.

| `--values` | The file holds | Size with 16 comparisons |
|---|---|---|
| `all` (default) | every change above the noise limit | 7.7 MB (1.0 MB compressed) |
| `main` | weekly averages that changed by more than 1% | 1.7 MB (0.5 MB compressed) |
| `latest` | every change in the latest comparison, and counts for the others | 0.2 MB |

Add `?selftest=1` to the page address to run its own check. It compares the listed changes with the
counts and prints PASS or FAIL.

**Markdown** (`--format md`, the default) is a shorter summary of the latest comparison, with missing
weeks from all comparisons.

## Publish the page

```sh
make publish-report FILE=reports/local/report-YYYY-MM-DD.html
```

This makes the file public. [publish.sh](../../deploy/pages/publish.sh) pushes it as the only commit
on the `gh-pages` branch. It stops if the attribution block is missing, or if the branch holds files
it did not create. CI cannot build the page, because PHAC files are not in this repository.

Set up once: Settings → Pages → Deploy from a branch → `gh-pages`, `/ (root)`.

## Daily run with Airflow (optional)

The DAG `drainlog_daily` runs fetch, load, dbt and the Markdown report every day at 07:17 UTC. This
setup is for local development only: it can start containers on your machine, and its passwords are
throwaway.

```sh
make airflow-up        # build the image, start PostgreSQL and Airflow
make airflow-seed      # optional: copy data/store into the store volume
make airflow-reports   # copy finished reports into reports/local/
make airflow-down      # stop; the data is kept
```

Open http://127.0.0.1:8080 and log in with `airflow` / `airflow`. The DAG starts paused. Unpausing it
starts one run for the most recent 07:17 slot.

To rerun past days:

```sh
AF="docker compose -f docker-compose.yml -f docker-compose.airflow.yml exec airflow-scheduler airflow"
$AF backfill create --dag-id drainlog_daily --from-date 2026-12-19 --to-date 2026-12-22
```

`--to-date` is read as midnight, so this covers 19, 20 and 21 December. Runs for past days skip
`fetch`, because old files can't be downloaded, and write the report as of that day. Steps that use
the database take turns. A failed step is retried twice, five minutes apart.

## Scheduled collection

| Workflow | Runs in | Saves |
|---|---|---|
| `.github/workflows/collect-metadata.yml` | this repository | one line per file in `metadata/fetch-log.jsonl`, on the `metadata` branch |
| `deploy/collector/collect.yml` (template) | a private repository | raw files, manifests and the fetch log |

A failed or rejected fetch is logged and fails the run. The private workflow also fails when the last
successful fetch in the public log is more than 60 hours old. In the public log, `byte_size` is the
size of the file. `content_length` is the response header, which counts compressed bytes.

To set up the private repository:

1. In this repository, run `collect-metadata` once by hand. It creates the `metadata` branch.
2. Get the digest of a published image:
   `docker buildx imagetools inspect ghcr.io/sergiodreamer/drainlog-ca:<commit sha>`.
3. Copy `deploy/collector/collect.yml` to `.github/workflows/collect.yml` in the private repository.
   Replace `REPLACE_WITH_DIGEST` with the characters after `sha256:`, and push.
4. Run `collect` once by hand. It stops at once if the repository is not private.

## Image

After the tests pass on `main`, CI publishes an image tagged with the commit. It is public, needs no
login, and holds only code:

```sh
docker pull --platform linux/amd64 ghcr.io/sergiodreamer/drainlog-ca:<commit sha>
```

It is built for linux/amd64 only. On other machines, use `make build`.
