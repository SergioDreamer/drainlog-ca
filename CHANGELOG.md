# Changelog

## V1 (one rule for the size of a change), 2026-12

- The dbt marts and the Markdown report now count relative difference from the old value,
  `|new - old| / |old|`, as the page already did. Before, they divided by the larger of the two
  values. A change from 0 now has no relative difference; for `w_avg` it stays a main finding.
- Effect on the local data, all 16 comparisons: 16 weekly averages moved from note to main
  (comparison 1: 11; comparison 4: 5), 29,979 to 29,995. No other field or comparison changed tier.
  `make test-integration` now expects 29,719 main changes over its 13 comparisons, before 29,703.
- `reports/report-2026-12-29.md` was regenerated: its counts are the same (680 rows, 747 values: 113
  and 634); the percentages and the order of the 50 largest changes differ.
- `tests/comparison.py`, the independent row check from V0, still divides by the larger value.
- Local checks: `make lint` clean; `make test` 90 passed, 15 skipped;
  `make test-integration` 2 passed; `dbt build` PASS=85.

## V1 (published page), 2026-12

- `make publish-report FILE=...` (`deploy/pages/publish.sh`): publishes one HTML report on GitHub
  Pages. How it works and the setup: `README.md`, "Published page".
- Both reports link PHAC's own list of data changes and say that the findings are not matched
  against it. `reports/report-2026-12-29.md` was regenerated; only that line was added.
- On a phone the method view no longer scrolls sideways.
- Local checks: `make lint` clean; `make test` 89 passed, 15 skipped; the page's own check 91 PASS,
  0 FAIL, served over HTTP from a subfolder as on GitHub Pages; the publishing script against a
  local Git remote, 16 of 16 checks.

## V1 (scheduled collector), 2026-12

- `drainlog fetch-metadata --log FILE` (`src/drainlog/metadata.py`): fetches both files into a
  temporary directory, appends one JSON line per file with the outcome, SHA-256, size and four
  response headers, and discards the files. `new_content` compares with the last accepted file.
  `error` keeps the kind of failure only, because the full message can quote bytes from the server.
- `drainlog check-fresh --log FILE --max-age-hours 60`: exit 1 if the last successful fetch of
  either dataset is older. Failed fetches do not count. It also reads a store's `fetch-log.jsonl`.
- `.github/workflows/collect-metadata.yml` (public, metadata only) and
  `deploy/collector/collect.yml` (template for the private repository, raw files). How they work and
  the setup: `README.md`, "Scheduled collection". Decisions and acceptance: `docs/03-v1-plan.md`, T7.
- Local checks: `make lint` clean; `make test` 89 passed, 15 skipped; actionlint 1.7.12 reports
  nothing. The shell steps of both workflows were run against local Git remotes, 10 of 10 checks:
  first run, unchanged files, rejected response, no network, unreachable remote, a push refused
  once, only the log on the branch, raw files committed, old public log, public repository refused.
- Not yet run: either workflow on GitHub, and the 7-day acceptance.

## V1 (HTML report), 2026-12

- `drainlog report --format html` (`src/drainlog/report_html.py`, page in
  `src/drainlog/templates/report.html`): one self-contained interactive page built from the dbt
  marts, with four views: overview, all changes, coverage and missing weeks, method and
  attribution. It covers every captured version, each compared with the one before it. No
  external scripts, fonts or requests; all text is escaped; two runs are byte-identical.
- `--values all|main|latest` sets which old and new values the file holds (default `all`). Counts
  are always complete; values at or below the noise threshold are counted, never listed. The
  values of a comparison are read by the page only when that comparison is opened.
- The page counts the size of a change from the old value, `(new - old) / |old|` (owner decision
  2026-12-31), and shows it as a percentage, with the multiple from 2× up, for example
  `+150% (2.5×)` for 10 to 25. A value that was 0 reads "from 0"; a value that became blank reads "now blank".
  The bar beside it runs left for a decrease and right for an increase; a full half is 100% and a
  cut bar is more than doubled. The size chart, the size filter, the detail panel and the CSV
  column `percent_change_from_old` use the same measure.
- The page names `min` and `max` "lowest on record" and "highest on record": PHAC's data
  dictionary describes them as the lowest and highest weekly average recorded over the years for
  the same epidemiological week. In the local data every week of the year with more than one year
  (18,240 of them) carries one `min` and one `max` on all its rows, equal to the lowest and highest
  weekly average among them.
- The Markdown report and the dbt models are unchanged; `--format md` is the default.
- Owner decisions 2026-12-30: the HTML report is the main product and is not derived from the
  Markdown report; G1 scope (b) covers every changed field of a version pair, shown with paging
  and filters (`docs/g1-licence-review.md`, section 4); `docs/03-v1-plan.md` T6 is updated.
- Local compose data as of 2026-12-29: 16 comparisons, 147,595 changed values above the noise
  threshold (29,979 weekly averages above 1%, 117,616 smaller or other), 453,045 at or below it;
  1,323 disappeared rows in 93 runs, of which 48 are gaps inside a series (92 weeks). The latest
  comparison shows the same counts as the Markdown report (680 rows, 747 values: 113 and 634).
  The page's own check passes on all three `--values` settings (91, 91 and 46 checks).
  `make lint test`: 69 passed, 15 skipped. The HTML file is not committed.
- Difference recorded, nothing tuned: the page counts 71 places with a change in the latest
  comparison and the Markdown matrix lists 55 locations: the page counts a location with a site
  and the same location without one as two places, the matrix groups by location name.
- Difference recorded, nothing tuned: the marts measure a change against the larger of the two
  values and the page against the old one. A change from 10 to 25 is 60% in the marts and the
  Markdown report and +150% on the page, and 16 weekly averages in the smaller group (comparison 1: 11; comparison 4: 5) show between +1.00% and +1.01% on the
  page. Aligning the marts is a backlog item.
- In the latest comparison the 375 changed `max` values sit in 102 series and weeks of the year,
  and the 253 changed `min` values in 83, because these two values repeat on the rows of every
  year.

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
