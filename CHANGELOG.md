# Changelog

## V1 (dbt models), 2026-12

- dbt-core 1.12.8 and dbt-postgres 1.11.0 in the images; dbt build artifacts stay out of git and the image.
- Staging views `stg_aggregate` and `stg_trend`; mart tables `versions`, `revisions`, `row_status`,
  `gaps`, `current` and `history` in separate `staging` and `marts` schemas.
- Versioning: consecutive captures of identical content collapse, a reversion (A, B, A) is a new
  version; relative difference with noise/main/note tiers (`noise_threshold` 0.000001,
  `main_threshold` 0.01, exactly 1% is `note`).
- `make dbt` runs `dbt build` against the compose database: 8 models and 76 data tests (84 nodes).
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
