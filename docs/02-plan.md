# 02 Plan — V0 (Python → PostgreSQL), G3 approved

Scope: V0 only, per [01-design.md](01-design.md). No dbt, Airflow, Kubernetes, Terraform, Prometheus, SeaweedFS, reports or publishing; no cloud resources. Raw data and `*.csv` stay out of git. One task = one session = one PR; the owner commits.

**Inputs.** `data/wayback/{aggregate,trend}/` (13 + 18 captures, some gzip) as `source=wayback`; the 2026-12-07 seed copies from the private stopgap repo (`drainlog-ca-raw/objects/04ec541a…` aggregate, `231a3bc7…` trend; seed time zone unconfirmed) as `source=seed`, plus the two 2026-12-11 stopgap captures (`0ebcf5c4…`, `6456807…`, times from the stopgap log) as `source=stopgap`.
**Defaults (change at G3).** Python 3.14.11 (fall back to 3.13 only if a wheel fails in `python:3.14.11-slim`; document why); `httpx` (HTTP) and `typer` (CLI), stdlib `csv`; `psycopg[binary]` 3; `pytest`; `ruff`; `uv` lock file; tests run inside the Docker image (CI parity) with Postgres 18 from compose; actions pinned by version to Node 24-compatible releases (verified in Task 1).

## Tasks

**1. Scaffold, container, CI.** `pyproject.toml`, locked deps, `src/drainlog/` stubs, `tests/`, `Dockerfile`, `Makefile` (`lint`, `test`, `up`, `down`), `docker-compose.yml` (PostgreSQL 18 only), `.github/workflows/ci.yml`.
- Accept: image builds on 3.14.11-slim with all wheels (or documented 3.13 fallback); `make lint test` green; CI green on a push; no secrets.
- Verify: `docker build -t drainlog:dev . && docker run --rm drainlog:dev drainlog --help`; `make lint test`; `docker compose up -d --wait && docker compose down`; `git grep -iE 'password|secret|token'` reviewed.
- Learn: reproducible Python container builds, lock files, a first CI pipeline.

**2. Schema and profile.** `schema.py` (aggregate 14 columns and key; trend 12/13 columns, `min/max` vs `t_low/t_high` normalised to canonical lower/upper plus original names, no meaning or key claimed; malformed files rejected and counted) and `profile.py` (row count, columns, fingerprint, aggregate key uniqueness).
- Accept: unit tests with tiny synthetic CSVs cover both trend variants, a malformed file, and duplicate aggregate keys; profile of all 31 Wayback files + 2 seeds matches the hypothesis-test header findings.
- Verify: `make test`; `docker run --rm -v "$PWD/data:/data:ro" drainlog:dev drainlog profile /data/wayback/aggregate/20240823221734.csv`.
- Learn: defensive parsing and schema-drift detection.

**3. Store and fetch.** `store.py` (S3-style interface, local-directory backend; layout `raw/{dataset}/{YYYYMMDDTHHMMSSZ}--{sha256}.csv`, `manifests/{dataset}/{sha256}.json`, `fetch-log.jsonl`; raw files never edited or deleted) and `fetch.py` (sequential downloads, repo-naming User-Agent, ETag/Last-Modified conditional requests, SHA-256, status and headers logged).
- Accept: same hash → log entry only (no new file or manifest); changed content → new raw file; 304 handled; network tests use a local fake HTTP server, no live PHAC calls in CI.
- Verify: `make test`; rerun the store test twice and `diff` the directory listing.
- Learn: immutable object layout, idempotency, HTTP caching semantics.

**4. Load and import.** `load.py`: PostgreSQL tables for snapshots (hash, dataset, source, capture time, fingerprint, original columns, status) and aggregate/trend rows (history, never overwritten); `drainlog import-wayback` reads gzip transparently; rejected files are counted, not loaded; capture time comes from the filename (Wayback capture date, not publish time).
- Accept: all 13 aggregate + 18 trend + 2 seeds load; both trend variants present; a malformed file is rejected with zero rows loaded; rerun adds no rows or files.
- Verify: `make up`; in containers on the `drainlog_default` network run `drainlog import-wayback`, `import-index` and `load` twice; `psql -c "select dataset, count(*) from raw.snapshots group by 1"` and store file hashes identical after both runs.
- Learn: idempotent PostgreSQL loading and transaction boundaries.

**5. Acceptance tests and close-out.** Integration tests over the real local data (skipped in CI where data is absent) plus CI-safe synthetic equivalents; update README/STATE/changelog.
- Accept: (a) idempotent rerun; (b) both trend variants; (c) malformed rejected; (d) the 13 historical aggregate pairs plus the 2026-12-07 seed reproduce 213,050 observed value changes and 1,323 disappearing keys (rules as in 01-design.md); (e) CI green; (f) no secrets.
- Verify: `make test-integration` (prints both counts); CI run URL; `git grep` secret check.
- Learn: testing against known real-data answers, separating CI-safe from data-dependent tests.

## Decisions recorded (owner, 2026-12-13)
1. Seed capture times: 2026-12-07 10:18 / 10:26 owner local time = UTC-5 (EST), stored as 15:18Z / 15:26Z; the original note is kept.
2. All four stopgap objects are loaded. Counts in (d) are defined on the 13 Wayback captures + the 12-07 seed only; the Dec 11 files are extra history, checked separately.
3. `httpx` + `typer` chosen over stdlib: common in modern Python teams; cost is two more pinned dependencies (typer pulls in click).

## Unverified until Task 1
Exact action versions (Node 24-compatible), the Postgres 18 patch, and that all wheels install on 3.14.11-slim.
