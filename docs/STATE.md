# STATE

- **Current gate:** G2 (design). G0 approved 2026-12-10 ("APPROVED: G0").
- **Last decision (2026-12-10):** requirements approved. Polling model, hybrid runtime, storage and the name `drainlog-ca` confirmed. Budget caps in USD: US$21/month dev/test, US$7/month after development. French report TBD. **Owner exception:** a throwaway stopgap collector is built separately in the private repo `drainlog-ca-raw` (https://github.com/SergioDreamer/drainlog-ca-raw), from [stopgap-collector-brief.md](stopgap-collector-brief.md). It is not the design and must not be used as a base for docs or code.
- **Repo:** local `main`, remote `origin` = https://github.com/SergioDreamer/drainlog-ca.git. The owner commits and pushes.
- **Next task:** Package 2 (Design) -> `docs/01-design.md`, then stop at G2. Planning note for Package 3: make a minimal collector an early task.
- **Side tasks:** stopgap collector ([brief](stopgap-collector-brief.md)), revision hypothesis test ([brief](hypothesis-test-brief.md), output `docs/hypothesis-test.md`), prospect search (prompt is local only: `_local/g1-prospect-search-prompt.md`, gitignored). Nobody contacted yet; contact in batches of ~6, as many as possible.
- **Open questions:** whether PHAC actually revises published values (hypothesis test). Pending, needs attention: G1 prospective-user search.
- **Unverified items:** tracked inline in 00-requirements.md (GitHub limits, GHCR default visibility, EKS price, dataset licence, data schema).
