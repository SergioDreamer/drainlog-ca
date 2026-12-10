# 00 Requirements — drainlog-ca (DRAFT, awaiting G0)

Plan B name if beneficiaries dislike it: `wastewater-watchdog-ca`. Nothing here is approved until "APPROVED: G0".

## 1. Purpose
Public, reproducible service that snapshots the PHAC National Wastewater Monitoring of Pathogens downloads, detects revisions to previously published records and stale or missing data, and publishes a dated data-quality report.
Beneficiaries: public-health analysts, researchers, journalists, community groups. **Demand is UNVERIFIED until G1.**
Secondary goal (equal weight): hands-on Kubernetes, Terraform, Docker/CI-CD, orchestration/dbt, observability, with honest claims tracked in [claims.md](claims.md).

## 2. Scope
In: `wastewater_aggregate.csv`, `wastewater_trend.csv`, snapshots, revision/staleness/gap detection, static dated quality report (English).
Optional V3: Rt modelling CSV. Out: COVID variants CSV, forecasting, health advice, virus-level dashboard, ML, arbitrary user input, commercial use, TypeScript, French report (TBD, see [backlog.md](backlog.md)).
Base URL: https://health-infobase.canada.ca/src/data/wastewater/

## 3. Functional requirements
| ID | Requirement |
|----|-------------|
| F1 | Download both files without overloading PHAC's server: send a User-Agent that says who we are and links to the repo, ask the server "has this changed?" before re-downloading when it supports that, and never make many requests at once. |
| F2 | Keep every distinct version of each file as a raw snapshot that is never edited or deleted. Name it with a SHA-256 hash of its content plus the download time. If we download a version we already have (same hash), nothing new is saved, so re-running is safe. Also save the server's response headers and the download time. |
| F3 | Detect, per (site, virus, week): revised (value changed vs. earlier snapshot), missing (previously present, now absent), added, unchanged. |
| F4 | Measure how out of date the data is: time since we last saw the content change, time since our last successful download, and the difference between PHAC's stated "last updated" date and what we actually observe. |
| F5 | Publish a weekly dated static report carrying the attribution notice (section 5). |
| F6 | Collector and processing logic exist once (one image/CLI) and run unchanged from Actions, Dagster/K8s CronJob and EKS. |

## 4. Polling model (to confirm at G0)
| Phase | Frequency | Purpose |
|---|---|---|
| V0 discovery (~2-3 weeks) | every 6 hours, at an odd minute (e.g. 07:17, not 07:00, because many scheduled jobs start on the hour) | learn when PHAC really publishes and whether files change mid-week |
| Normal operation | daily, at an odd minute | catch revisions within a day with very little load on PHAC |
| Report | weekly, after PHAC's usual publish time | dated quality report |

Where it runs: GitHub Actions is the always-on collector and the backup until V2 ends. The local Kubernetes (k3s/kind) setup with Dagster is the demo; it isn't always on, so Actions keeps the snapshot history unbroken. AWS EKS is for short runs only.

## 5. Data terms (G1 blocker)
Canada.ca terms allow NON-COMMERCIAL reproduction "unless otherwise specified" if we (a) exercise due diligence on accuracy, (b) state full title and author, (c) state our copy reproduces the version at [original URL]. https://www.canada.ca/en/transparency/terms.html
G1 must verify no dataset-specific licence overrides this. **No raw data or derived report is published before G1.** Every published output carries the attribution notice. Commercial use needs written PHAC permission.

## 6. Storage
- Raw snapshots are **not** in this repo (`data/` is gitignored). Aggregate file observed locally at ~8.7 MB (2026-12-03); others <200 KB.
- Chosen: a **private companion GitHub repo** written by the Actions collector (free, no AWS credentials needed); **MinIO** on k3s for the Kubernetes demo; **S3** only in the short Terraform run, after G4. The code talks to all three through one common storage layer so it doesn't change.
- Public repo holds only snapshot metadata (hash, headers, timestamp), which may also keep the repo active (risk R3).
- Private repo size/retention limits: UNVERIFIED, check in Design.

## 7. CI/CD requirements
- Use only GitHub's standard free Linux runners (the machines that run workflows), never the paid larger ones. Pin each GitHub Action to a fixed version so updates can't silently change the build. After a merge to `main`, build the Docker image, tag it with the commit ID, and push it to GHCR (GitHub's image registry) using the built-in `GITHUB_TOKEN`.
- Package visibility set explicitly to public and checked from a logged-out machine (acceptance criterion; default visibility UNVERIFIED).
- Artifacts: small, short retention, never raw snapshots (whether public repos draw on the shared 500 MB pool: UNVERIFIED).
- Workflows triggered by pull requests from forks (other people's copies of the repo) don't get our secrets, so nothing can be deployed from a fork.
- CI only runs `terraform plan` (preview). `terraform apply` (real changes) is manual, needs my approval in GitHub (G4). AWS access should use short-lived temporary credentials via OIDC (GitHub proves its identity to AWS, so no permanent keys are stored) with a role limited to the minimum permissions needed. This is my recommendation, not verified.
- Scheduled workflows: run at an odd minute and add a heartbeat (a small regular sign of life, such as a metadata commit, so we notice if the schedule stops). GitHub reportedly disables schedules after 60 days of repo inactivity and has a 5-minute minimum interval; both UNVERIFIED, to be sourced in Design. GHCR is "currently free", not guaranteed (see the cost notes in claims.md).

## 8. Cost (hard)
Local k3s/kind default. AWS/EKS only for 1-2 day runs. Dev/test cap US$21/month; after development US$7/month (set by the owner, 2026-12-10; replaces the earlier CA$30/CA$10). Exceeding a cap needs a written justification and my approval. One-command up/down, owner+expiry tags, AWS Budgets alert, auto-destroy, post-destroy leftover check, no NAT gateway without approved cost. `terraform plan` shows estimated cost before G4. EKS price ($0.10/h) UNVERIFIED.

## 9. Success metrics (by end of V2)
| Goal | Metric | Threshold | Evidence |
|---|---|---|---|
| Impact | Named outside person says the report helps a specific task | >=1, or "no validated user" recorded | feedback in claims.md |
| Impact | Output accuracy | >=1 real PHAC revision or gap detected and manually confirmed vs source. If PHAC revises nothing in the window, an injected revision proves the pipeline but is **not** an impact claim | before/after snapshots |
| Skills | Operate without the agent | rebuild from repo, diagnose an injected failure, recover (LLM-assisted build is fine; operation is the test) | timed self-test log |
| Skills | Gaps closed | K8s, Terraform, CI/CD each one working, tested, explainable artifact | repo checklist |
| Career | Portfolio package | public repo, diagram, runbook, demo, honest write-up | exists, links work |

Failure signals: G1 finds no usable data or a licence blocker (stop or switch source); no reply after contacting six prospects (continue as learning project, claim no impact).

## 10. Constraints, assumptions, risks
- Versions: latest stable, pinned and verified in Design.
- ~10 h/week; weeks are calendar estimates; >~10 h overrun per deliverable triggers a cut proposal.
- R1 The licence may be specific to this dataset. R2 PHAC's "last updated" dates are inconsistent, so we need our own definition of how old the data is. R3 GitHub may switch off our schedule after inactivity; whether commits made by a workflow count as activity is UNVERIFIED. R4 Whether retired sites stay in the files, the earliest week and the exact columns are UNVERIFIED (resolved in V0). R5 The stack is heavy for this little data and time; we may need to cut parts. R6 My local sample files come from one download, so they contain no earlier versions to compare.

## 11. G0 decisions (owner, 2026-12-10)
1. Polling model (section 4) and hybrid runtime: confirmed.
2. Storage choice (section 6): confirmed.
3. G1 prospect search: not done, and not needed for G0. It must be done before any data or report is published. Once there is something to show, the owner will ask for a Perplexity search query to find prospects.
4. Name `drainlog-ca`: confirmed. Renaming the local folder is deferred until after this chat's work is finished.
5. Budget caps are in USD (AWS bills in USD), so no exchange rate is needed.

## 12. Glossary
- **Revision**: PHAC changes a value it already published. **Gap**: a week/site/virus that should exist but doesn't.
- **Snapshot**: a saved copy of a downloaded file at one point in time. **Hash (SHA-256)**: a fingerprint of the file's content; same content, same hash.
- **Idempotent**: running it twice gives the same result as running it once.
- **Private companion repo**: a second, private GitHub repo that stores the raw snapshots.
- **MinIO / S3**: file storage services (MinIO runs locally, S3 is on AWS).