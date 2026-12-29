# PROJECT: Canadian Wastewater Freshness & Revision Monitor
Owner: SergioDreamer (public GitHub repo from day one).

## 0. Operating rules (every task)
- Assume nothing outside /docs. If something is missing or ambiguous, ask me (interactive question if available; otherwise stop and ask in text). Never invent requirements, data fields, URLs, licences, prices or versions.
- Work only on the current deliverable. Out-of-scope ideas: one line in docs/backlog.md, then move on.
- External claims need a link or are marked "unverified".
- Lean docs: aim for <= 2 pages each; extend or split only if it is justified for the project or for showing the target skills (Kubernetes, Terraform, CI/CD, orchestration/dbt, observability). State the justification in the file.
- Never run terraform apply/destroy, create cloud resources, push to main, or publish data without "APPROVED: <gate>" from me.
- After each task report: what changed, what was verified (commands and results), what is unverified.
- Keep docs/STATE.md current (current gate, last decision, next task, open questions). Every new task starts by reading STATE.md and this file.
- Commit small and often (I aim for a daily commit/push). Conventional commit messages.

## 1. Purpose
Purpose: a public, reproducible service that snapshots PHAC National Wastewater Monitoring of Pathogens downloads, detects observed changes to previously published records and stale or missing data, and publishes a dated data-quality report.
Primary owner goal: hands-on practice that closes specific engineering knowledge and skill gaps and produces verifiable portfolio deliverables for Kubernetes, Terraform on AWS, Docker/CI-CD, Airflow, dbt Core, and Prometheus/Grafana.
Secondary goal: make the service a useful, non-commercial public archive and data-quality monitor. Potential beneficiaries are public-health analysts, researchers, journalists and community groups; demand is UNVERIFIED.
Non-goals: forecasting, health advice, a virus-level dashboard, ML, hosting arbitrary user input, commercial use.
This is not a big-data or scale demonstration. It is a real-world data-correctness problem used deliberately as a platform lab. The design must document a lean production alternative such as cron + S3 + DuckDB alongside the chosen stack and explain why the extra components are intentional.

## 2. Sources and licence
Core: wastewater_aggregate.csv (weekly, per site/virus), wastewater_trend.csv (current snapshot). Base: https://health-infobase.canada.ca/src/data/wastewater/
Working dashboard: https://health-infobase.canada.ca/wastewater/
Optional V3: Rt modelling CSV. Out of scope: COVID variants CSV.
Known: no vintage archive (we snapshot ourselves); PHAC pages show inconsistent "last updated" metadata.
Licence: Canada.ca terms permit NON-COMMERCIAL reproduction "unless otherwise specified" if we (a) exercise due diligence on accuracy, (b) state the full title and author, (c) state that our copy reproduces the version at [original URL]. https://www.canada.ca/en/transparency/terms.html
No OGL-Canada v2.0 designation was identified for the current CSV URLs; the located Open Government Portal record lists older `covidLive` URLs, so whether OGL applies without an explicit designation is unresolved. Partner-laboratory rights remain an open consideration. G1 was approved on 2026-12-29 for publication scopes (a) counts and (b) selected old/new values; scope (c) raw-file redistribution is held pending the PHAC IP reply. Every published output must carry the attribution notice. Prospect outreach remains pending; make no adoption or demand claim. Commercial use is out of scope without written PHAC permission.
Keep raw PHAC data and snapshots outside the public code licence (Apache-2.0, see `LICENSE`). `DATA_LICENSE.md` records the non-commercial terms, attribution, source URLs, the capture-time rule and the licence uncertainty, and every published report carries the attribution block with its own capture times. The licence question was emailed to `nmlwastewater@phac-aspc.gc.ca` on 2026-12-27; no reply as of 2026-12-29.
UNVERIFIED (resolve in V0 or G1): earliest weekstart, current columns, live freshness, retired-site persistence, whether OGL applies to the current CSV URLs without an explicit designation, and partner-laboratory third-party rights.

## 3. Stack (change only via a gate)
Python, Airflow OSS, dbt Core, PostgreSQL (in-cluster on K8s), raw snapshots via one S3-style layer (local directory, SeaweedFS on local K8s, S3 on AWS), Docker, GitHub Actions + GHCR, kind/k3s locally, Terraform on AWS, Prometheus + Grafana. Optional V3: Go freshness exporter (learning goal, not performance). TypeScript: out of scope.
Design package must check 8-10 current postings from small/medium non-bank/insurer tech companies in Canada to confirm the stack is relevant; report conflicts, don't silently change.

## 4. Cost rules (hard requirements)
- Local k3s/kind is the default for development and demos.
- AWS/EKS only for short runs of 1-2 days. EKS control plane is $0.10/hour (verify current price before use).
- Dev/test cap US$21/month; post-development US$7/month. Exceeding needs a written justification and my approval.
- Automate: one-command up/down scripts; resources tagged with owner + expiry; AWS Budgets alert; destroy automatically on schedule or failure; a post-destroy check that lists leftover resources; avoid costly extras (e.g., NAT gateway) unless I approve after you show the cost.
- Always show estimated cost with `terraform plan` before G4 approval.

## 5. Deliverables
Modified-C execution order: Python -> Postgres -> dbt -> Airflow -> Docker/CI -> local K8s -> short AWS/Terraform run. Use the 13 aggregate and 18 trend historical captures immediately for V0/V1 end-to-end tests; do not wait for live changes.
If setup stalls the vertical slice for more than ~6 hours without end-to-end data flow, defer Grafana, then SeaweedFS, to V2.5 rather than cutting them permanently. Keep local K8s and AWS evidence separate.
V0 (wk 1-2): download, hash and profile both files; document findings; containerised ingestion into immutable raw snapshots; end-to-end historical change and schema-drift checks. Exit: idempotent rerun and historical capture pairs processed successfully.
V1 (wk 3-4): dbt models (current, history, revisions, gaps); Airflow schedule + one backfill; tests for missing/revised/unchanged; static quality report with attribution; CI builds and publishes image.
V2 (wk 5-6): local K8s deployment (Airflow Helm) with failure-recovery tests; Prometheus metrics (source age, last success, changed historical rows, rejected rows); short AWS/Terraform run then verified destroy; architecture diagram, runbook, demo.
V3 (stretch, gated): Rt source, Go exporter.
Time box: if a deliverable exceeds ~10 hours over plan, stop and propose a scope deferral that preserves the end-to-end slice and quality.

## 6. Gates (stop for "APPROVED: Gx")
G0 requirements; G1 data terms/source check and time-boxed prospect outreach (data terms approved 2026-12-29 for scopes a and b; scope c held; outreach pending); G2 design; G3 plan; G4 any cloud spend / terraform apply / public data release; G5 deliverable review. Engineering is not frozen while G1 outreach awaits replies.

## 7. Packages (one task each, or narrower)
1 Requirements -> docs/00-requirements.md (ask questions first; stop at G0).
2 Design -> docs/01-design.md (architecture diagram, data model, tech rationale, rejected alternatives, posting check; stop at G2).
3 Plan -> docs/02-plan.md (tasks <= 1 session, acceptance criteria, verification commands; stop at G3).
4+ Execution: one task at a time, PR per task, tests, changelog; stop at each gate.

## 8. Done = tests pass locally and in CI; no secrets committed; docs updated; unverified items listed; no scope additions.

## 9. FIRST ACTION
Read this file and docs/STATE.md first. Follow the current deliverable and gate state. If requirements needed for that deliverable are missing or ambiguous, ask a focused question before proceeding; do not invent ground truth.

## 10. Stopgap collector (owner exception, 2026-12-10)
A throwaway collector lives in a separate private repo (`drainlog-ca-raw`), built from [docs/stopgap-collector-brief.md](../docs/stopgap-collector-brief.md). Its only job is to save raw PHAC snapshots early. It is NOT the design: do not use it as a base or requirement for design/code, and do not make it a design dependency. Its saved data may be used as input. Keep it collecting silently and verify the repaired unattended schedule at the next tick.

## 11. Working conventions (owner decision, 2026-12-10)
- The owner makes all commits and pushes. Never run `git commit`, `git push` or rewrite history. At the end of a task, suggest a one-line conventional message and list the changed files. No Co-authored-by trailer.
- Docs, commit messages and code comments describe the project, not how it was produced. The stopgap and hypothesis briefs are in `docs/`; other working prompts (e.g. the prospect search) live in `_local/` (gitignored); keep them there.
- Docs are written for the owner and future readers in plain language (see the glossary in docs/00-requirements.md).
- Technical learning/portfolio guides live in `docs/guides/<tech>.md` (lowercase slug, no numeric prefix, starting with `docs/guides/dbt.md`). They are living documents updated as the project grows. Propose each new guide with a short justification and wait for owner approval before creating it. Never put PHAC data or derived PHAC values in them before G1.
- Call historical value differences "observed changes" unless an official PHAC notice or verified source confirms the cause. Never use "correction" as the default label.
- Do not claim PHAC adoption, named external users, health outcomes or production scale without evidence recorded in docs/claims.md.
