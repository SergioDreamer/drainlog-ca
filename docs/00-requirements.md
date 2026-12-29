# 00 Requirements — drainlog-ca (approved at G0, 2026-12-10; Modified-C decision, 2026-12-11)

Plan B name if beneficiaries dislike it: `wastewater-watchdog-ca`.

## 1. Purpose, goals and framing
The project purpose is a public, reproducible service that snapshots PHAC National Wastewater Monitoring of Pathogens downloads, detects observed changes to previously published records and stale or missing data, and publishes a dated data-quality report.

For the owner, the primary goal is hands-on practice that closes specific engineering knowledge and skill gaps and produces verifiable portfolio deliverables for Kubernetes, Terraform on AWS, Docker/CI-CD, Airflow, dbt Core, and Prometheus/Grafana. The secondary goal is that the service becomes a useful, non-commercial public archive and monitor. Potential beneficiaries are public-health analysts, researchers, journalists and community groups. **Demand is UNVERIFIED; outreach runs in parallel and does not block engineering.**

The owner already has production big-data experience. This is not a scale demonstration. It is a real-world data-correctness problem—silent historical value changes, vanished keys, trend schema flip-flops, and identical-byte reloads—used deliberately as a platform lab. Claims must be tracked in [claims.md](claims.md) and supported by evidence.

The chosen stack is intentionally heavier than the data requires. A lean production alternative is cron-scheduled Python, S3, DuckDB and static output; the design must document that alternative and the platform-learning benefits and costs that justify the chosen stack.

## 2. Scope
In: `wastewater_aggregate.csv`, `wastewater_trend.csv`, snapshots, observed-change/staleness/gap detection, static dated quality report (English).
Optional V3: Rt modelling CSV. Out: COVID variants CSV, forecasting, health advice, virus-level dashboard, ML, arbitrary user input, commercial use, TypeScript, French report (TBD, see [backlog.md](backlog.md)).
Base URL: https://health-infobase.canada.ca/src/data/wastewater/
Working dashboard URL: https://health-infobase.canada.ca/wastewater/

## 3. Functional requirements
| ID | Requirement |
|----|-------------|
| F1 | Download both files without overloading PHAC's server: send a User-Agent that says who we are and links to the repo, ask the server "has this changed?" before re-downloading when it supports that, and never make many requests at once. |
| F2 | Keep every distinct version of each file as a raw snapshot that is never edited or deleted. Name it with a SHA-256 hash of its content plus the download time. If we download a version we already have (same hash), nothing new is saved, so re-running is safe. Also save the server's response headers and the download time. |
| F3 | Detect, per (site, virus, week): observed value changes vs. an earlier snapshot, missing (previously present, now absent), added and unchanged records. A historical value difference is not a confirmed PHAC correction without an official notice or other verified source. |
| F4 | Measure how out of date the data is: time since we last saw the content change, time since our last successful download, and the difference between PHAC's stated "last updated" date and what we actually observe. |
| F5 | Publish a weekly dated static report carrying the attribution notice (section 5). |
| F6 | Collector and processing logic exist once (one image/CLI) and run unchanged from Actions, Airflow on Kubernetes and EKS. |

## 4. Polling model
| Phase | Frequency | Purpose |
|---|---|---|
| V0 discovery (~2-3 weeks) | every 6 hours, at an odd minute (e.g. 07:17, not 07:00, because many scheduled jobs start on the hour) | learn when PHAC really publishes and whether files change mid-week |
| Normal operation | daily, at an odd minute | catch revisions within a day with very little load on PHAC |
| Report | weekly, after PHAC's usual publish time | dated quality report |

Where it runs: GitHub Actions is the always-on collector and the backup until V2 ends. The local Kubernetes (k3s/kind) setup with Airflow is the demo; it isn't always on, so Actions keeps the snapshot history unbroken. AWS EKS is for short runs only.

The 13 aggregate and 18 trend Wayback captures are the immediate historical test dataset. V0/V1 must use them to run change detection and schema-drift handling end to end now; the project does not wait for enough live changes.

## 5. Data terms and publishing gate
Canada.ca terms allow NON-COMMERCIAL reproduction "unless otherwise specified" if we (a) exercise due diligence on accuracy, (b) state full title and author, (c) state our copy reproduces the version at [original URL]. https://www.canada.ca/en/transparency/terms.html
No OGL-Canada v2.0 designation was **identified** for the current `/src/data/wastewater/` CSVs, and no Open Government Portal record or resource lists either filename; the only PHAC wastewater record lists older `covidLive` URLs. Whether OGL applies without an explicit designation is unresolved. Partner-laboratory third-party rights remain an open consideration. The evidence is in [g1-licence-review.md](g1-licence-review.md).

**G1 approved 2026-12-29 for publication scopes (a) counts and (b) selected old/new values; scope (c) raw-file redistribution is held pending PHAC's IP reply.** Every published output carries the required attribution and source link. Commercial use needs written PHAC permission. Prospect outreach remains pending; do not claim adoption or validated demand. The licence question was emailed to PHAC on 2026-12-27; PHAC referred it to its IP team on 2026-12-29 with an 8+ week turnaround.

Structural compliance rules:
1. Keep raw PHAC CSVs and saved snapshots out of the Apache-2.0-licensed public code repository.
2. `DATA_LICENSE.md` excludes PHAC data and snapshots from the code licence and records the Government of Canada non-commercial terms, source URLs, PHAC attribution, the capture-time rule and the known licence uncertainty.
3. Record an evidence-backed distinction between the code licence and the licence or terms governing PHAC data.

## 6. Storage
- Raw snapshots are **not** in this repo (`data/` is gitignored). Aggregate file observed locally at ~8.7 MB (2026-12-03); others <200 KB.
- Chosen: a **private companion GitHub repo** written by the Actions collector (free, no AWS credentials needed); a local directory in V0/V1 and **SeaweedFS** on k3s for the Kubernetes demo (MinIO Community is archived; see [01-design.md](01-design.md)); **S3** only in the short Terraform run, after G4. The code talks to all three through one common storage layer so it doesn't change.
- Public repo holds only snapshot metadata (hash, headers, timestamp), which may also keep the repo active (risk R3).
- Private repo size/retention limits: UNVERIFIED, check in Design.
- Grafana and then SeaweedFS may be deferred to V2.5 if setup prevents the end-to-end slice from flowing, but neither is permanently cut.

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
| Impact | Named outside person says the report helps a specific task | >=1, or "no validated user" recorded; outreach is time-boxed and does not block engineering | feedback in claims.md |
| Impact | Output accuracy | >=1 historical PHAC value change or gap detected end to end and checked against the captured source files. A live change is useful but not required. Use "observed change", not "correction", unless cause is verified | before/after captures |
| Skills | Operate it on my own | rebuild from the repo, diagnose an injected failure and recover, without outside help (assisted building is fine; operating it is the test) | timed self-test log |
| Skills | Gaps closed | K8s, Terraform, CI/CD each one working, tested, explainable artifact | repo checklist |
| Career | Portfolio package | public repo, diagram, runbook, demo, honest write-up | exists, links work |

Failure signals: no data or a hard licence prohibition is found (stop or switch source); no prospect replies (continue as the primary platform-learning project and make no adoption claim).

## 10. Constraints, assumptions, risks
- Versions: latest stable, pinned and verified in Design.
- ~10 h/week; weeks are calendar estimates. Do not invent a live-update-count stop rule.
- R1 Exact OGL coverage and partner-laboratory rights are unverified. R2 PHAC's "last updated" dates are inconsistent, so we need our own definition of how old the data is. R3 GitHub may switch off our schedule after inactivity; whether commits made by a workflow count as activity is UNVERIFIED. R4 Whether retired sites stay in the files, the earliest week and exact columns are UNVERIFIED for the current files and are checked in V0. R5 The stack is heavy for this little data; the design must make the tradeoff explicit. R6 Live cadence remains unknown, but historical captures remove the need to wait before implementation.

## 11. G0 decisions (owner, 2026-12-10)
1. Polling model (section 4) and hybrid runtime: confirmed.
2. Storage choice (section 6): confirmed.
3. G1 outreach: run broadly in parallel with engineering. It is not a prerequisite for design or application development, but no data or report is published before G1.
4. Name `drainlog-ca`: confirmed. Renaming the local folder is deferred until the owner decides.
5. Budget caps are in USD (AWS bills in USD), so no exchange rate is needed.

## 12. Modified-C decisions (owner, 2026-12-11)
1. The project purpose remains the PHAC snapshot, change-detection and quality-reporting service. Skills-first portfolio engineering is the owner's primary goal; useful public-service monitoring is the secondary parallel goal.
2. Use the chosen platform stack as an intentional lab. Do not claim or imply production big-data scale.
3. Build a working vertical slice in this order: Python -> Postgres -> dbt -> Airflow -> Docker/CI -> local K8s -> short AWS/Terraform run.
4. Keep K8s local work separate from AWS/Terraform cloud work in docs, evidence and claims.
5. If setup stalls the vertical slice for more than ~6 hours without end-to-end data flow, defer Grafana first and the local object store (SeaweedFS) second to V2.5. Do not permanently cut the deferred components.
6. Use the 13 aggregate and 18 trend historical captures immediately for V0/V1 tests. Drop the "stop if fewer than two live changes by 2027-01-15" rule.
7. Claims are evidence-gated: no adoption, external-user, health-outcome or production-scale claim without confirmation, and no "correction" claim without a verified cause.

## 12a. G2 stack changes (owner, 2026-12-13)
Airflow replaces Dagster; SeaweedFS replaces the archived MinIO Community; PostgreSQL 18.x, dbt-core 1.12.8, Kubernetes 1.37. Rationale and pins are in [01-design.md](01-design.md).

## 13. Glossary
- **Observed change**: A published value differs between two captured source files. Cause is unknown unless verified. **Gap**: a week/site/virus that should exist but doesn't.
- **Snapshot**: a saved copy of a downloaded file at one point in time. **Hash (SHA-256)**: a fingerprint of the file's content; same content, same hash.
- **Idempotent**: running it twice gives the same result as running it once.
- **Private companion repo**: a second, private GitHub repo that stores the raw snapshots.
- **SeaweedFS / S3**: file storage services (SeaweedFS runs locally on Kubernetes, S3 is on AWS). **Airflow**: a scheduler that runs steps in order, retries failures and replays past dates (backfill).
