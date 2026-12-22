# Changelog

## V0 (Python → PostgreSQL), 2026-12

- `drainlog` CLI in one container image: `fetch`, `profile`, `import-wayback`, `import-index`, `load`.
- Immutable, content-addressed raw store with a fetch log; idempotent reruns.
- Known CSV layouts only; anything else is rejected and counted.
- PostgreSQL `raw` schema that can be rebuilt from the store.
- CI: lint, tests against PostgreSQL 18, image build and smoke test.
- Acceptance checks on historical captures (`make test-integration`).
