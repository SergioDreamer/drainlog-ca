# STATE

- **Current gate:** G0 (requirements). All open items answered by the owner on 2026-12-10; waiting for the literal "APPROVED: G0".
- **Last decision (2026-12-10):** polling model, hybrid runtime, storage and the name `drainlog-ca` confirmed. Budget caps now in USD: US$21/month dev/test, US$7/month after development. Renaming the local folder is deferred until the owner says so. French report TBD. **Owner exception:** a throwaway stopgap collector is built separately in the private repo `drainlog-ca-raw` (https://github.com/SergioDreamer/drainlog-ca-raw), from [stopgap-collector-brief.md](stopgap-collector-brief.md). It is not the design and must not be used as a base for docs or code.
- **Repo:** local `main`, remote `origin` = https://github.com/SergioDreamer/drainlog-ca.git. The owner pushes manually.
- **Next task:** Package 2 (Design) after G0 approval. Planning note for Package 3: make a minimal collector an early task, because prospects need real snapshots and revisions to look at, and collecting starts only when the collector exists.
- **Side tasks:** stopgap collector ([brief](stopgap-collector-brief.md)), revision hypothesis test ([brief](hypothesis-test-brief.md), output `docs/hypothesis-test.md`), prospect search (prompt is local only: `_local/g1-prospect-search-prompt.md`, gitignored). Prospects: contact in batches of ~6, as many as possible; nobody contacted yet.
- **Open questions:** none for G0. Open: validate the value (do revisions exist?) before contacting prospects. Pending, needs attention: G1 prospective-user search (nobody contacted yet).
- **Unverified items:** tracked inline in 00-requirements.md (GitHub limits, GHCR default visibility, EKS price, dataset licence, data schema).
