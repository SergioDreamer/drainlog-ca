# 00 Requirements — drainlog-ca (DRAFT, awaiting G0)

Plan B name if beneficiaries dislike it: `wastewater-watchdog-ca`. Nothing here is approved until "APPROVED: G0".

## 1. Purpose
Public, reproducible service that snapshots the PHAC National Wastewater Monitoring of Pathogens downloads, detects revisions to previously published records and stale or missing data, and publishes a dated data-quality report.
Beneficiaries: public-health analysts, researchers, journalists, community groups. **Demand is UNVERIFIED until G1.**
Secondary goal (equal weight): hands-on Kubernetes, Terraform, Docker/CI-CD, orchestration/dbt, observability, with honest claims tracked in [claims.md](claims.md).

## 2. Scope
In: `wastewater_aggregate.csv`, `wastewater_trend.csv`, snapshots, revision/staleness/gap detection, static dated quality report (English).
Optional V3: Rt modelling CSV. Out: COVID variants CSV, forecasting, health advice, virus-level dashboard, ML, arbitrary user input, commercial use, TypeScript, French report (parked, see [backlog.md](backlog.md)).
Base URL: https://health-infobase.canada.ca/src/data/wastewater/

## 3. Functional requirements
| ID | Requirement |
|----|-------------|
| F1 | Fetch both files with a polite policy (identifiable User-Agent, conditional requests where supported, no parallel hammering). |
| F2 | Store every distinct version as an immutable raw snapshot named by SHA-256 + fetch timestamp; storing an already-known hash is a no-op (idempotent). Record response headers and fetch time. |
| F3 | Detect, per (site, virus, week): revised (value changed vs. earlier snapshot), missing (previously present, now absent), added, unchanged. |
| F4 | Measure staleness: time since last observed content change and since last successful fetch, plus the gap between PHAC's stated "last updated" and what we observe. |
| F5 | Publish a weekly dated static report carrying the attribution notice (section 5). |
| F6 | Collector and processing logic exist once (one image/CLI) and run unchanged from Actions, Dagster/K8s CronJob and EKS. |

## 4. Polling model (to confirm at G0)
| Phase | Frequency | Purpose |
|---|---|---|
| V0 discovery (~2-3 weeks) | every 6 h, off the top of the hour | learn real publish day/time, mid-week changes |
| Steady state | daily, off the top of the hour | catch revisions within a day at negligible load |
| Report | weekly, after the usual publish window | dated quality report |

Hybrid runtime: GitHub Actions is the always-on collector (safety net through V2); k3s/kind + Dagster is the demo runtime; EKS only for short runs. The demo runtime is not always on, so Actions keeps the history unbroken.

## 5. Data terms (G1 blocker)
Canada.ca terms allow NON-COMMERCIAL reproduction "unless otherwise specified" if we (a) exercise due diligence on accuracy, (b) state full title and author, (c) state our copy reproduces the version at [original URL]. https://www.canada.ca/en/transparency/terms.html
G1 must verify no dataset-specific licence overrides this. **No raw data or derived report is published before G1.** Every published output carries the attribution notice. Commercial use needs written PHAC permission.

## 6. Storage
- Raw snapshots are **not** in this repo (`data/` is gitignored). Aggregate file observed locally at ~8.7 MB (2026-12-03); others <200 KB.
- Chosen: a **private companion GitHub repo** written by the Actions collector (no AWS credentials, free); **MinIO** on k3s for the K8s demo; **S3** only in the short Terraform run, after G4. Code uses one storage interface for all three.
- Public repo holds only snapshot metadata (hash, headers, timestamp), which may also keep the repo active (risk R3).
- Private repo size/retention limits: UNVERIFIED, check in Design.

## 7. CI/CD requirements
- Free standard GitHub-hosted Linux runners only; no larger runners. Pin action versions. Image built on merge to main, tagged with commit SHA, pushed to GHCR with `GITHUB_TOKEN`.
- Package visibility set explicitly to public and checked from a logged-out machine (acceptance criterion; default visibility UNVERIFIED).
- Artifacts: small, short retention, never raw snapshots (whether public repos draw on the shared 500 MB pool: UNVERIFIED).
- Forked-PR workflows get no secrets; CI cannot deploy from forks.
- CI runs `terraform plan` only. `apply` is manual, behind an approval environment (G4). AWS access via short-lived OIDC with a least-privilege role (design recommendation, not verified).
- Scheduled workflows: off-peak minute plus heartbeat. The 60-day inactivity disable and 5-minute minimum are UNVERIFIED claims to be sourced in Design. GHCR is "currently free", not guaranteed (see cost register in claims.md).

## 8. Cost (hard)
Local k3s/kind default. AWS/EKS only for 1-2 day runs. Dev/test cap CA$30/month; post-development CA$10/month. One-command up/down, owner+expiry tags, AWS Budgets alert, auto-destroy, post-destroy leftover check, no NAT gateway without approved cost. `terraform plan` shows estimated cost before G4. EKS price ($0.10/h) and USD/CAD rate UNVERIFIED.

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
- R1 Licence may be dataset-specific. R2 PHAC "last updated" metadata is inconsistent, so source age needs our own definition. R3 Actions schedules may auto-disable; whether workflow-made commits count as activity is UNVERIFIED. R4 Retired-site persistence, earliest weekstart and columns UNVERIFIED (V0). R5 Stack is heavy for the dataset size and time box; cuts may be needed. R6 Local sample files are one download, not a vintage archive.

## 11. Open items for G0
1. Confirm polling model (section 4) and hybrid runtime.
2. Confirm storage choice (section 6).
3. G1 prospect search (pending, needs attention, none contacted yet).
4. Confirm name `drainlog-ca`.
