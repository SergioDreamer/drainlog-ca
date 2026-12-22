# Claims register (only what is actually done and evidenced)

| Claim | Evidence | Date | Status |
|---|---|---|---|
| The throwaway stopgap collector stores PHAC aggregate and trend CSV bytes by SHA-256 and records each fetch in JSON Lines. | Pushed in private `drainlog-ca-raw`; local implementation and two live runs against PHAC passed. | 2026-12-10 | Verified locally |
| The Dec 7 seed aggregate and trend files exactly match the first live downloads. | Byte-for-byte comparison; matching SHA-256 values and sizes for both files. | 2026-12-10 | Verified locally |
| The stopgap workflow passes static GitHub Actions linting. | `actionlint` 1.7.12 passed with no findings. | 2026-12-10 | Verified locally |
| Historical Wayback captures contain observed value changes and vanished keys in the PHAC aggregate and trend CSVs. | 13 aggregate and 18 trend captures documented in `docs/hypothesis-test.md`; private evidence in `data/analysis/`. Three matched examples are in `data/handcheck/`. | 2026-12-11 | Verified by capture analysis; cause unverified |
| A live PHAC reload can produce identical bytes. | The stopgap collector recorded HTTP 200 responses for both files on 2026-12-11. `Last-Modified` was 2026-12-09 17:02:38 GMT, while both SHA-256 hashes matched the Dec 7 seed files. | 2026-12-11 | Verified by live fetch logs |
| The trend schema has historical drift. | `weekStart` appeared in 2025-08 and later captures alternated between `min/max` and `t_low/t_high` fields, as documented in `docs/hypothesis-test.md`. | 2026-12-11 | Verified by capture analysis |
| The project uses PHAC data as a small, real-world data-correctness case, not as a big-data workload. | Requirements frame the chosen platform stack as an intentional lab; the observed aggregate file is about 8.7 MB with about 64.6k rows. | 2026-12-11 | Project decision |
| The V0 pipeline reproduces the historical counts from raw files: 213,050 aggregate rows with a value difference (of which 125,825 differ by at most one part in a million and 86,740 by more than 0.1%) and 1,323 disappearing keys. | `make test-integration` on local captures (13 Wayback aggregate captures plus the Dec 7 seed); rules in `tests/comparison.py`. The threshold split was measured in a one-off local run. | 2026-12-22 | Verified locally; cause unverified |

## Cost register notes
- GHCR is "currently free" per GitHub, not a permanent guarantee. Re-check before relying on it (unverified; source to be added in Design).

## Stopgap limits
- The private collector is throwaway and is not a design dependency.
- The owner reports the collector later ran unattended and captured a live PHAC update on 2026-12-11 (aggregate +28,676 bytes, trend -666 bytes, new hashes). This is one observation from the owner's logs, not yet recorded in this repo as evidence; do not infer cadence from it.
- The original Dec 7 seed HTTP status and response headers were not captured and cannot be reconstructed from the CSV bytes alone.

## Licence register
- The working dashboard is `https://health-infobase.canada.ca/wastewater/`.
- Non-commercial reproduction is permitted subject to Government of Canada Terms and Conditions: accuracy due diligence, source URL and attribution.
- Exact OGL-Canada v2.0 coverage for the current `/src/data/wastewater/` CSVs is unverified. The located Open Government Portal record lists older `covidLive` URLs.
- Raw PHAC data and snapshots must remain outside the public code licence. `DATA_LICENSE.md` is required before publication.
- Partner-laboratory third-party rights remain an open consideration.
- This uncertainty does not block local/private pipeline engineering. It blocks publication of raw PHAC data and derived public reports until G1.

## Claim boundaries
- Say "observed change" unless an official PHAC notice or other verified source confirms a cause; do not assume "correction".
- Do not claim PHAC adoption, named external users, health outcomes, or production scale without documented evidence.
- Keep evidence for local Kubernetes and AWS/Terraform separate. Local success does not prove cloud success, and vice versa.

## External feedback
_No prospective user contacted yet._
