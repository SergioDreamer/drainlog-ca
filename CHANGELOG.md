# Changelog

## V1 (scheduled collector, finding only), 2026-12

- Stopgap schedule checked through the GitHub API (recorded in `docs/STATE.md`): the workflow is
  active; 44 of 73 six-hour slots ran between 2026-12-11 and 2026-12-29, starting up to 5.92 hours
  late (median 3.58, each run counted against the latest slot before it), which matches GitHub's
  documented delays and drops for scheduled runs. The run of 2026-12-29 20:00 UTC failed on PHAC
  timeouts. T7 itself is not started: its files and acceptance are agreed first.

## V1 (CI and image), 2026-12

- `.github/workflows/ci.yml`: a `dag-test` job runs `make airflow-test`; a `publish-image` job runs
  only for a push to `main`, after `lint-and-test` and `dag-test`, and pushes
  `ghcr.io/sergiodreamer/drainlog-ca:<commit sha>` with `GITHUB_TOKEN`. It is the only job with
  `packages: write`; pull requests never reach it. `actions/checkout` is pinned to the commit of
  v7.0.1 and keeps no credentials; the publish job also checks the repository name, and every job
  has a time limit. The image is linux/amd64 only.
- `Dockerfile`: image labels (source repository, licence, description); `make build` adds the
  commit as the revision label. Source files are made readable for the non-root runtime user
  whatever their mode on the build host. The test image includes `airflow/`, so `make lint` covers
  the DAG.
- The package is public by owner decision (2026-12-29); `docs/03-v1-plan.md` is updated. A new
  package starts private and the owner sets it to public after the first push.
- Local checks: actionlint 1.7.12 reports nothing; the runtime image has no `.csv` or `.jsonl`
  file; a build with a mode-600 source file still runs as the non-root user. Not yet run: the
  workflow on GitHub, the visibility change and a logged-out pull.

## V1 (Airflow in Docker Compose), 2026-12

- `airflow/dags/drainlog_daily.py`: DAG `drainlog_daily`, `17 7 * * *` UTC, `catchup=False`, one
  active run, `fetch → load → dbt build → report`, two retries five minutes apart. Each step is a
  container of the project image started with `DockerOperator`; the image is a run parameter.
- A run for an earlier UTC day (a backfill, or a logical date before the start day) skips `fetch`
  and reports with `--as-of` set to that day. `load`, `dbt build` and `report` share the one-slot
  pool `drainlog_db`, because a backfill starts several runs at once and two `dbt build` steps on
  one database fail.
- `docker-compose.airflow.yml`: Airflow 3.4.1 with LocalExecutor (API server, scheduler, DAG
  processor), metadata in a separate `airflow` database on the same PostgreSQL 18, web interface
  on 127.0.0.1:8080, store and reports in named volumes. Development only: the scheduler mounts
  the Docker socket and the passwords are marked throwaway values.
- `make airflow-up`, `airflow-down`, `airflow-test`, `airflow-seed`, `airflow-reports`.
  `tests/test_dag.py` (13 tests: import, schedule, order, retries, pool, the past-run rule) runs
  inside the Airflow image and is skipped by `make test`.
- Local acceptance, 2026-12-30 UTC, Docker Desktop on macOS. Before the pool was added: a manual
  run with a live download succeeded and added two captures (125 to 127); the scheduled run for the
  29 December slot wrote a `report-2026-12-29.md` byte-identical to the published one, after its
  `load` failed once because two source files in the locally built image could not be read by its
  non-root user; a two-date backfill failed one `dbt build`, which passed on retry. With the pool:
  a backfill for 19 to 21 December ran three runs side by side, every step succeeding on the first
  try; a manual run for a past date with an image tag that did not exist failed in `load`, and the
  retry five minutes later succeeded once the tag existed. Later on 2026-12-30 the owner unpaused
  the DAG and triggered a run from the web interface: the scheduled run for that day's 07:17 slot
  (started 16:40 UTC) and the manual run (16:46 UTC) both downloaded live and succeeded, every step
  on its first try (captures 127 to 131). Not verified: the schedule firing at 07:17 by itself
  (both scheduled runs so far started when the DAG was unpaused), and a Linux host, where the
  Docker socket group differs (`DOCKER_GID`). `make lint test`: 53 passed, 15 skipped; `make
  airflow-test`: 13 passed; `make test-integration`: 2 passed.

## V1 (Markdown report), 2026-12

- `drainlog report` writes a deterministic Markdown data-quality report from the dbt marts. The
  as-of date defaults to the UTC date of the latest capture and names the file; two runs against
  the same database and date are byte-identical. `drainlog captures` prints the capture manifest
  in an aligned table (aggregate version number, trend `yes`/`no`).
- Report sections: attribution block, freshness, latest-pair counts and a location × measure
  matrix, the 50 largest main-tier changes, all-pairs disappeared keys and gaps (up to 50 each),
  note-tier counts, and method and limits. No causes, health advice or virus-level interpretation.
- `tests/test_report.py`: 7 synthetic tests, including a golden file, empty and single-version
  databases, a non-UTC as-of boundary, a byte-identical CLI rerun and a missing-marts error.
- First published report: `reports/report-2026-12-29.md`, under G1 scopes (a) and (b). Local
  compose data: 16 aggregate pairs, 680 revised keys in the latest pair (747 changed fields: 113
  main, 634 note, 0 noise), 1,323 missing events / 1,318 distinct keys, 92 gaps. The trend total is
  21 snapshots / 20 pairs, one fewer than the 21 pairs in the task note; the 125 captures include
  the 33-capture T1 set already in the compose database. No data was dropped. `make lint test`: 53
  passed, 2 skipped; `make dbt`: PASS=85.

## V1 (data and code licences), 2026-12

- `docs/g1-licence-review.md`: 26-row evidence table covering the Canada.ca Terms and Conditions,
  OGL-Canada v2.0, Open Government Portal coverage, partner-laboratory rights and the exact dataset
  title and author, each with an official link, quoted wording and the date checked.
- OGL-Canada v2.0 is not identified as covering the two current CSV URLs; no portal record or
  resource exists for either filename, and the only PHAC wastewater record lists older `covidLive`
  URLs. Drainlog relies on the Canada.ca terms instead, for non-commercial reproduction only.
- Publication scope: counts and selected old/new values are in scope; raw-file redistribution is
  held pending a reply from PHAC. The licence question was emailed to
  `nmlwastewater@phac-aspc.gc.ca` on 2026-12-27. PHAC replied on 2026-12-29 that it was
  referred to its IP team, with a turnaround of eight weeks or more.
- G1 approved 2026-12-29 for report scopes (a) and (b); raw-file redistribution (c) remains held
  and prospect outreach is pending. Reports may now be published with the attribution block.
- `DATA_LICENSE.md`: separates the code licence from PHAC data, quotes the terms relied on, states
  the pass-through obligation on reusers, and lists the three open questions. Contains no PHAC data.
- `LICENSE`: Apache License 2.0, verbatim except the appendix copyright line (`Copyright 2026 Serhii
  Zamrii`). `pyproject.toml` declares `license = "Apache-2.0"`; the Dockerfile copies the file into the
  image so the package metadata carries it; `README.md` and `DATA_LICENSE.md` name the licence and link
  it.

## V1 (dbt models), 2026-12

- dbt-core 1.12.8 and dbt-postgres 1.11.0 in the images; dbt build artifacts stay out of git and the image.
- Staging views `stg_aggregate` and `stg_trend`; mart tables `versions`, `revisions`, `row_status`,
  `gaps`, `current` and `history` in separate `staging` and `marts` schemas.
- Versioning: consecutive captures of identical content collapse, a reversion (A, B, A) is a new
  version; relative difference with noise/main/note tiers (`noise_threshold` 0.000001,
  `main_threshold` 0.01, exactly 1% is `note`).
- `make dbt` runs `dbt build` against the compose database: 8 models and 77 data tests (85 nodes).
- Synthetic pytest acceptance for every rule (`tests/test_dbt.py`); the real-data acceptance in
  `make test-integration` adds 13 pairs, 213,050 revised keys, 1,323 missing keys and `w_avg`
  143,305 noise / 29,703 main.

## V0 (Python → PostgreSQL), 2026-12

- `drainlog` CLI in one container image: `fetch`, `profile`, `import-wayback`, `import-index`, `load`.
- Immutable, content-addressed raw store with a fetch log; idempotent reruns.
- Known CSV layouts only; anything else is rejected and counted.
- PostgreSQL `raw` schema that can be rebuilt from the store.
- CI: lint, tests against PostgreSQL 18, image build and smoke test.
- Acceptance checks on historical captures (`make test-integration`).
