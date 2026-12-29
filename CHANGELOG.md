# Changelog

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
