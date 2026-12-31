# 03 Plan — V1 (dbt → report → Airflow → image), awaiting approval

Longer than two pages on purpose: it is the full specification for dbt and orchestration work, so each task can be built without guessing. Reference: [01-design.md](01-design.md), [02-plan.md](02-plan.md), [STATE.md](STATE.md).

## Rules for every task
- One task at a time. Before writing code: restate the task, list the files you will touch, ask open questions, wait for "GO".
- Touch only the task's listed files (plus its tests, `CHANGELOG.md`, `docs/STATE.md`). Anything else: ask. New ideas: one line in `docs/backlog.md`.
- Never guess versions, URLs, licence terms or data fields. Verify with a link or say "unverified". If a pinned package will not install, stop.
- No secrets, no raw PHAC data or snapshots in git, no cloud resources. Derived reports are allowed
  only under the G1 scopes (a) counts and (b) selected old/new values, with the attribution block;
  raw-file redistribution (c) stays out. The owner makes all commits.
- Done = `make lint test` passes, docs updated, and a report of commands run, results, and what was not verified.

## Decisions (owner, 2026-12-22)
Stale = no new file content for more than 10 days (also show the age of the newest week). Airflow runs in Docker Compose (Kubernetes is V2). Report is Markdown first, HTML later. Image stays private (changed 2026-12-29, below). Scheduled collector is the last task. Tiers and cut-offs: design section 2.

## Decisions (owner, 2026-12-29)
The image is public. It holds only code that is already public in this repository, and the requirements (section 7) and the design (section 4) ask for public visibility checked from a logged-out machine. A public package cannot be made private again. T3, T4, T6 and T7 are approved as one batch and reviewed together.

## Proposed, confirmed by approving this plan
- **D1.** Airflow starts our image with `DockerOperator`, so the same image runs unchanged and maps to Kubernetes pods in V2. Cost: Airflow gets the Docker socket, which is control of the host; local development only, UI bound to 127.0.0.1.
- **D2.** `unchanged` rows are counted per version pair, not stored one by one.

## Order
T1 → T2 → T3 → T4 → T6 → T7. T5 (licence review) is independent and can run at any time.

## T1. dbt models
Files: `dbt/`, `pyproject.toml`, `uv.lock`, `Dockerfile`, `Makefile`, `tests/`, `README.md`.
Ask first: the exact `dbt-postgres` version compatible with `dbt-core==1.12.8` and Python 3.14 (verify on PyPI).
- Sources: `raw.snapshots`, `raw.captures`, `raw.aggregate_rows`, `raw.trend_rows` (see `src/drainlog/load.py`). dbt never writes to `raw`.
- A **version** is a loaded snapshot at a point in capture order (order by `captured_at`, then `snapshot_id`); consecutive captures of the same snapshot collapse into one. A reversion is a new version. Compare neighbouring versions. This matches `tests/comparison.py`.
- Key: `(Location, site, weekstart, measureid)`, trimmed. Values: trimmed; numbers compared exactly as `numeric` (`11` = `11.0`); non-numbers as text.
- Relative difference `|new-old| / |old|` (owner decision 2026-12-31; until then the larger of the two values); equal values are not a change.
- Vars: `main_threshold: 0.01`, `noise_threshold: 0.000001`. Tier per changed field: `noise` if ≤ noise; `main` if field is `w_avg` and > `main_threshold` (or no relative difference: blank↔value, or an old value of 0); otherwise `note`.
- Models: `stg_aggregate`; `versions` (pair list with capture times and added/missing/revised/unchanged counts); `current` (latest version); `history` (every row with first and last capture time); `revisions` (one row per key, pair and changed field: old, new, relative difference, tier); `row_status` (added and missing keys per pair); `gaps` (a missing key that is interior to its series `(Location, site, measureid)` in the newer version, with rows both before and after; `gap_kind` is `single_week` when both neighbours are exactly 7 days away, otherwise `multi_week`). Trend stays a staging model only: no key is proven.
- dbt tests: unique and not-null keys, accepted tier values. `make dbt` runs `dbt build` against the compose database.
- Accept (CI, synthetic data): cases for revised, missing, added, unchanged, reversion, gap, each tier and the 1% boundary (exactly 1% is `note`).
- Accept (local real data, Wayback + seed only): 13 pairs; 213,050 revised keys; 1,323 missing keys; `w_avg` changes: 143,305 noise, 29,719 main (29,703 before the change of 2026-12-31). Extend `make test-integration`. If a number differs, report it; do not tune the rules or the expected value.

## T2. Markdown report
Files: `src/drainlog/report.py`, `src/drainlog/cli.py`, `tests/`, `reports/`, `.gitignore`,
`README.md`, `docs/STATE.md`, `CHANGELOG.md`.
Ask first: the exact PHAC dataset title and author for attribution (from the PHAC page or T5); do not invent them.
- `drainlog report --db URL --as-of YYYY-MM-DD --out DIR` writes `DIR/report-<as-of>.md`, using only captures up to the end of that UTC day. Same database and date give identical bytes (stable sorting, no current time, fixed number format). Default output `reports/local/`, gitignored.
- Sections: title and as-of; attribution (title, author, source URL, statement that this reproduces the version at that URL, compared capture times); freshness (days since new content was first seen, stale if > 10, age of newest `weekstart`, note that this depends on how often we capture); main findings for the latest version pair (counts by virus and location, then the 50 largest with old and new values); disappeared keys and gaps (counts, up to 50 listed); note-tier counts; method and limits (observed changes, not confirmed corrections; noise excluded; cause unknown).
- No virus-level interpretation, health advice or causes.
- Accept: golden-file test on synthetic data; two runs identical; empty database and single-version cases produce a clear message.
- **Amended at implementation (owner decisions Q1–Q7, 2026-12-29).** The as-of date defaults to
  the UTC date of the latest capture and names the file; there is no wall-clock timestamp. Each
  table shows up to 50 rows. Main findings add a location × measure matrix of distinct revised
  keys with at least one main- or note-tier change (noise-only keys excluded). The latest-pair
  section reports changed keys and fields by tier; disappeared keys and gaps cover all pairs,
  newest pair first. `drainlog captures` prints an aligned capture listing (aggregate version
  number, trend `yes`/`no`). Freshness shows the newest `weekstart` with its age and the age of
  the week's end. The first published report is `reports/report-2026-12-29.md`; the golden file is
  `tests/golden/report-synthetic.md`. No new dbt model and no change to the pinned real-data
  numbers in T1.

## T3. Airflow in Docker Compose
Files: `airflow/`, `docker-compose.airflow.yml`, `Makefile`, `tests/`, `README.md`.
Ask first: D1 still agreed; the official Compose setup for Airflow 3.4.1 and provider version (link them).
- Airflow 3.4.1, LocalExecutor, metadata in a separate database on the same PostgreSQL 18. UI on 127.0.0.1. No credentials in git beyond the marked throwaway dev password.
- DAG `drainlog_daily`, `17 7 * * *` UTC, `catchup=False`, one active run: `fetch → load → dbt build → report`. Retries 2 with delay. The store is a named volume.
- A past logical date (backfill) skips `fetch` (history cannot be downloaded) and reports with `--as-of` equal to that date.
- `make airflow-up`, `make airflow-down`.
- Accept: DAG import test; one manual run succeeds; one backfill of 3 past dates succeeds; a deliberately failed task retries. Record the commands and outputs.

## T4. CI and image
Files: `.github/workflows/ci.yml`, `Makefile`, `Dockerfile`, `README.md`.
Ask first: action versions (verify; Node 24-compatible).
- CI runs dbt build and tests on synthetic data. On push to `main` only, after tests pass, push `ghcr.io/sergiodreamer/drainlog-ca:<commit sha>` with `GITHUB_TOKEN`; `packages: write` on that job only. A new package starts private; the owner sets it to public after the first push.
- Accept: green run; package public and pulled from a logged-out machine; pull requests never push.

## T5. Licence review (G1 input)
Files: `docs/g1-licence-review.md`, `DATA_LICENSE.md` (draft).
- Evidence table: claim, official link, quoted wording, date checked, verified or unverified. Cover Canada.ca terms, whether OGL-Canada 2.0 covers the two current CSV URLs, partner-laboratory rights, exact title and author, and whether publishing (a) counts only, (b) selected old/new values, (c) raw files is permitted.
- Draft `DATA_LICENSE.md` (PHAC data is excluded from the code licence; attribution; non-commercial) and a short email to `nmlwastewater@phac-aspc.gc.ca`. The owner sends it.
- This is research, not legal advice. Do not state certainty the sources do not give.
- **Gate:** nothing derived from PHAC data is committed until the owner writes "APPROVED: G1". The owner decides the scope (a, b, c).

## T6. Interactive HTML report (after T2)
Files: `src/drainlog/report_html.py`, `src/drainlog/templates/`, `src/drainlog/cli.py`, `tests/`, `docs/g1-licence-review.md`, `docs/backlog.md`, `README.md`.
- Owner decision 2026-12-30: the HTML report is the main product. It is built from the dbt marts, not from the Markdown report, and covers every captured version, not only the latest pair. The Markdown report stays as it is for now.
- `drainlog report --format html` writes one self-contained file: no external scripts, fonts or trackers and no network requests; escaped values; deterministic; readable on a phone; accessible tables.
- Four views: overview; all changes, with filters, pages, a detail panel and a CSV download that carries the attribution block; coverage and missing weeks; method and attribution.
- Owner decision 2026-12-31: the page counts the size of a change from the old value, `(new - old) / |old|`. The marts use the same rule (T1).
- `--values all|main|latest` sets which old and new values the file holds; `all` is the default. Counts are always complete. Values at or below the noise threshold are counted and never listed.
- Accept: golden test on synthetic data; two runs are byte-identical; every count equals the marts and, for the latest pair, the Markdown report; the page's own check (`?selftest=1`) passes on the real data; the Markdown report is unchanged.
- The file is written to `reports/local/` and is not committed. GitHub shows HTML files as source, so the page is hosted on GitHub Pages from the branch `gh-pages`, published by hand (`README.md`, "Published page").

## T7. Scheduled collector
Files: `src/drainlog/metadata.py`, `src/drainlog/cli.py`, `.github/workflows/collect-metadata.yml`, `deploy/collector/collect.yml`, `tests/`, `README.md`, `docs/backlog.md`.
- Owner decisions 2026-12-30 and 2026-12-31: a new private repository `drainlog-ca-store`; no personal token, because each workflow writes only to its own repository; twice a day (UTC), private `17 9,21 * * *`, public `47 9,21 * * *`; the public log is `metadata/fetch-log.jsonl` on the branch `metadata`.
- Private workflow (`deploy/collector/collect.yml`, copied by the owner): runs `drainlog fetch` from the published image, pinned by digest, and commits the store. A malformed 200 response is kept there as evidence, marked rejected; the run fails.
- Public workflow: runs `drainlog fetch-metadata` from an image built from its own checkout and commits one line per file: time, dataset, URL, status, SHA-256, size, `new_content`, outcome, and the headers `ETag`, `Last-Modified`, `Content-Length`, `Content-Type`. The files are discarded.
- `new_content` compares with the last accepted file. `drainlog check-fresh` uses the last **successful** fetch of each dataset, because failed fetches are logged too. The private workflow runs it on the public log with a limit of 60 hours.
- Nothing reports that the private workflow stopped running; its failures reach the owner by GitHub's email (`docs/backlog.md`).
- Accept (before the push): lint and tests pass; a rejected response is logged and fails the run; `check-fresh` fails on an old log.
- Accept (live, 7 consecutive UTC days, for each workflow): a successful run on at least 5 days; no gap between successful runs longer than 48 hours; every change of `Last-Modified` in that week is in the log; the branch `metadata` holds only the metadata log. The stopgap stays until then; its files are then imported with `drainlog import-index`.
