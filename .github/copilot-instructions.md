# PROJECT: Canadian Wastewater Freshness & Revision Monitor
Owner: SergioDreamer (public GitHub repo from day one).

## 0. Operating rules (every task)
- Assume nothing outside /docs. If something is missing or ambiguous, ask me (interactive question if available; otherwise stop and ask in text). Never invent requirements, data fields, URLs, licences, prices or versions.
- Work only on the current deliverable. Out-of-scope ideas: one line in docs/backlog.md, then move on.
- External claims need a link or are marked "unverified".
- Lean docs: aim for <= 2 pages each; extend or split only if it is justified for the project or for showing the target skills (Kubernetes, Terraform, CI/CD, orchestration/dbt, observability). State the justification in the file.
- Never run terraform apply/destroy, create cloud resources, push to main, or publish data without "APPROVED: <gate>" from me.
- After each task report: what changed, what was verified (commands and results), what is unverified.
- Keep docs/STATE.md current (current gate, last decision, next task, open questions). Every new chat starts by reading STATE.md and this file.
- Commit small and often (I aim for a daily commit/push). Conventional commit messages.

## 1. Purpose
Public, reproducible service that snapshots PHAC National Wastewater Monitoring of Pathogens downloads, detects revisions to previously published records and stale/missing data, and publishes a dated data-quality report.
Beneficiaries: public-health analysts, researchers, journalists, community groups. Demand UNVERIFIED until G1.
Non-goals: forecasting, health advice, a virus-level dashboard, ML, hosting arbitrary user input, commercial use.
Secondary goal (equal weight): hands-on learning for Kubernetes, Terraform, Docker/CI-CD, orchestration/dbt, observability, with small-company-relevant tools and honest claims (maintain docs/claims.md of what is actually done).

## 2. Sources and licence
Core: wastewater_aggregate.csv (weekly, per site/virus), wastewater_trend.csv (current snapshot). Base: https://health-infobase.canada.ca/src/data/wastewater/
Optional V3: Rt modelling CSV. Out of scope: COVID variants CSV.
Known: no vintage archive (we snapshot ourselves); PHAC pages show inconsistent "last updated" metadata.
Licence: Canada.ca terms permit NON-COMMERCIAL reproduction "unless otherwise specified" if we (a) exercise due diligence on accuracy, (b) state the full title and author, (c) state that our copy reproduces the version at [original URL]. https://www.canada.ca/en/transparency/terms.html
G1 must verify no dataset-specific licence overrides this, and every published output must carry the attribution notice. Commercial use is out of scope without written PHAC permission.
UNVERIFIED (resolve in V0): earliest weekstart, columns, live freshness, retired-site persistence, dataset-specific licence.

## 3. Stack (change only via a gate)
Python, Dagster OSS, dbt Core, PostgreSQL (in-cluster on K8s), S3/MinIO for raw snapshots, Docker, GitHub Actions + GHCR, kind/k3s locally, Terraform on AWS, Prometheus + Grafana. Optional V3: Go freshness exporter (learning goal, not performance). TypeScript: out of scope.
Design package must check 8-10 current postings from small/medium non-bank/insurer tech companies in Canada to confirm the stack is relevant; report conflicts, don't silently change.

## 4. Cost rules (hard requirements)
- Local k3s/kind is the default for development and demos.
- AWS/EKS only for short runs of 1-2 days. EKS control plane is $0.10/hour (verify current price before use).
- Dev/test cap CA$30/month; post-development CA$10/month. Exceeding needs a written justification and my approval.
- Automate: one-command up/down scripts; resources tagged with owner + expiry; AWS Budgets alert; destroy automatically on schedule or failure; a post-destroy check that lists leftover resources; avoid costly extras (e.g., NAT gateway) unless I approve after you show the cost.
- Always show estimated cost with `terraform plan` before G4 approval.

## 5. Deliverables
V0 (wk 1-2): download, hash, profile both files; docs/data-findings.md; containerised ingestion into immutable raw snapshots. Exit: idempotent rerun; two snapshots a week apart diffed.
V1 (wk 3-4): dbt models (current, history, revisions, gaps); Dagster schedule + one backfill; tests for missing/revised/unchanged; static quality report with attribution; CI builds and publishes image.
V2 (wk 5-6): local K8s deployment (Dagster Helm) with failure-recovery tests; Prometheus metrics (source age, last success, changed historical rows, rejected rows); short AWS/Terraform run then verified destroy; architecture diagram, runbook, demo.
V3 (stretch, gated): Rt source, Go exporter.
Time box: if a deliverable exceeds ~10 hours over plan, stop and propose cuts (cut components, not quality).

## 6. Gates (stop for "APPROVED: Gx")
G0 requirements; G1 data terms/source check + >=1 prospective user contacted (before publishing data or reports); G2 design; G3 plan; G4 any cloud spend / terraform apply / public data release; G5 deliverable review.

## 7. Packages (one chat each, or narrower)
1 Requirements -> docs/00-requirements.md (ask questions first; stop at G0).
2 Design -> docs/01-design.md (architecture diagram, data model, tech rationale, rejected alternatives, posting check; stop at G2).
3 Plan -> docs/02-plan.md (tasks <= 1 session, acceptance criteria, verification commands; stop at G3).
4+ Execution: one task at a time, PR per task, tests, changelog; stop at each gate.

## 8. Done = tests pass locally and in CI; no secrets committed; docs updated; unverified items listed; no scope additions.

## 9. FIRST ACTION
Write no code. Create nothing yet. Read this file, list your assumptions, open questions and risks (including anything ambiguous), and wait for my answers.

## 10. Stopgap collector (owner exception, 2026-12-10)
A throwaway collector lives in a separate private repo (`drainlog-ca-raw`), built from [docs/stopgap-collector-brief.md](../docs/stopgap-collector-brief.md). Its only job is to save raw PHAC snapshots early. It is NOT the design: do not use it as a base or requirement for any doc or code here, and do not reference it as an existing component in design/plan docs. Its saved data may be used as input.

## 11. Working conventions (owner decision, 2026-12-10)
- The owner makes all commits and pushes. Never run `git commit`, `git push` or rewrite history. At the end of a task, suggest a one-line conventional message and list the changed files. No Co-authored-by trailer.
- Docs, commit messages and code comments describe the project, not how it was produced. Do not mention AI, agents, assistants or chats in them. The only AI note is one sentence in the README, which the owner will add. The stopgap and hypothesis briefs are in `docs/`; other working prompts (e.g. the prospect search) live in `_local/` (gitignored); keep them there.
- Docs are written for the owner and future readers in plain language (see the glossary in docs/00-requirements.md).
