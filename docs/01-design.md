# 01 Design — drainlog-ca (Package 2, awaiting G2)

## 1. Architecture

This design is intentionally detailed beyond the two-page target because it records the required
version, platform-limit, cost and job-posting evidence needed to approve a cross-platform gate.

```mermaid
flowchart LR
    PHAC["PHAC aggregate + trend CSVs"] --> FETCH["Python collector CLI<br/>User-Agent, conditional request, hash"]
    WAYBACK["13 aggregate + 18 trend<br/>historical captures"] --> FETCH

    FETCH -->|"raw write"| PRIVATE["Private companion Git repo<br/>immutable CSV snapshots"]
    FETCH -.->|"metadata-only workflow"| META["Public repo metadata<br/>hash, headers, time, outcome"]

    PRIVATE --> LOAD["Python load<br/>schema profile + validation"]
    LOCALDIR["Local directory<br/>V0/V1 development"] --> LOAD
    SEAWEED["SeaweedFS<br/>local Kubernetes storage"] --> LOAD
    S3["S3<br/>short AWS run"] --> LOAD

    LOAD --> PG["PostgreSQL<br/>versioned history"]
    PG --> DBT["dbt models<br/>current, history, revisions, gaps"]
    DBT --> REPORT["Dated static quality report<br/>attribution required"]

    AIRFLOW["Airflow<br/>DAGs, schedule, backfill"] --> FETCH
    AIRFLOW --> LOAD
    AIRFLOW --> DBT
    PROM["Prometheus"] --> GRAFANA["Grafana"]
    FETCH -->|metrics| PROM
    LOAD -->|metrics| PROM
    DBT -->|metrics| PROM

    GHCR["GHCR image<br/>same collector + processor"] --> GHA["GitHub Actions<br/>always-on collection + CI"]
    GHCR --> K8S["local k3s/kind<br/>Airflow demo"]
    GHCR --> EKS["short-lived EKS<br/>Terraform evidence"]
    GHA --> PRIVATE
    GHA --> META
    K8S --> SEAWEED
    EKS --> S3
```

**Walkthrough.** The same Python command-line interface (CLI) downloads the two PHAC files
sequentially, sends a repository-identifying User-Agent, uses conditional requests where supported,
and SHA-256 hashes each response. Two scheduled GitHub Actions workflows use that CLI: the private
companion workflow saves immutable raw files, while the public workflow saves metadata only. The
loader then records snapshots in PostgreSQL, dbt compares versions and produces the four models, and
the report consumes the tested models.

Airflow (an orchestrator: it runs scheduled steps in order, retries failures and replays past dates,
called a backfill) runs the same commands as Kubernetes tasks on local k3s/kind, with SeaweedFS as local
S3-compatible object storage; Terraform and EKS use S3 for a one- or two-day evidence run. Code talks to
all storage through one S3-style layer, and V0/V1 use a plain local directory behind it. GitHub Actions builds one versioned
image and publishes it to GHCR for all runtimes. Prometheus records source age, last success, changed
rows and rejected rows; Grafana is the local visual view. The workflows and runtime deployments are
separate evidence, so success in GitHub Actions or local Kubernetes does not prove an AWS result.

**Lean alternative.** A production service with this data volume could be cron-scheduled Python,
S3, DuckDB and static file output. That is simpler, cheaper and easier to operate. This project
intentionally uses PostgreSQL, dbt, Airflow, containers, Kubernetes, Terraform and observability
because the owner's primary goal is a hands-on platform lab, not a scale claim; the extra operating
cost and learning time are explicit tradeoffs. Airflow replaces the Dagster named at G0 (see section 3).

## 2. Data model and change rules

### Raw storage and licence boundary

Raw CSVs remain outside the public code licence and are not committed to this repository. For each
distinct content hash, the private companion repository stores:

```text
raw/{dataset}/{YYYYMMDDTHHMMSSZ}--{sha256}.csv
manifests/{dataset}/{sha256}.json
fetch-log.jsonl
```

`dataset` is `wastewater_aggregate` or `wastewater_trend`. The manifest records the source URL,
capture time, SHA-256, byte size, HTTP status, response headers, schema fingerprint and first-seen
time. The fetch log records every attempted request and its outcome; an identical hash appends a log
entry but does not create another raw file. This makes reruns idempotent without losing freshness
evidence.

The public workflow may commit only non-content metadata to the public repository. No response body,
raw row or derived report is published before G1. Before publication, `DATA_LICENSE.md` must exclude
PHAC data and snapshots from the code licence and record the source, author/attribution, exact capture
times, non-commercial terms and licence uncertainty.

### Confirmed schemas and normalisation

The aggregate CSV has 14 confirmed columns:
`Location, site, city, province, country, EpiYear, EpiWeek, weekstart, measureid, w_avg, min, max,
populationcoverage, pruid`. Its confirmed unique key is
`(Location, site, weekstart, measureid)`, tested across 14 aggregate versions.

The trend CSV has 12 columns before `weekStart` appeared in 2025-08 and 13 columns afterwards.
Its interval columns flip between `min/max` and `t_low/t_high`. The loader keeps the common fields,
stores `weekStart` as nullable for older files, preserves each interval pair in canonical lower/upper
columns, and records both the original column names and a schema fingerprint. V0 proves that values
are preserved; it does **not** claim that `min/max` and `t_low/t_high` have equivalent meaning.
`(Location, measureid)` is not accepted as a unique trend key because one capture contains duplicates.
All currently uninspected field meanings and the live publish cadence remain **UNVERIFIED**.

### Comparison models

All status models below use adjacent successful aggregate snapshots in capture-time order. Text is
trimmed and numerically equivalent forms such as `11` and `11.0` are treated as equal, matching the
[hypothesis test](hypothesis-test.md).

| Term/model | Exact definition |
|---|---|
| `current` | The most recently loaded aggregate snapshot and one row for each key in it. |
| `history` | Every loaded aggregate row joined to its immutable snapshot manifest; no prior version is overwritten. |
| `revised` / `revisions` | The same confirmed key exists in both adjacent snapshots and at least one of `w_avg`, `min`, `max` or `populationcoverage` differs after normalisation. This means **observed change**, not confirmed correction. The report shows only some of these prominently (see below). |
| `missing` | A key exists in the older adjacent aggregate snapshot but not in the newer one. Cause is not assigned. |
| `added` | A key does not exist in the older adjacent aggregate snapshot but exists in the newer one. |
| `unchanged` | The same key exists in both adjacent snapshots and all four compared value fields are equal after normalisation. |
| `gaps` | A `missing` aggregate key that is **interior** to its series: the newer version still has rows for the same `(Location, site, measureid)` both before and after the missing `weekstart`. `gap_kind` is `single_week` when both neighbours are exactly seven days away, otherwise `multi_week`; `days_before`/`days_after` record the distance to the nearest present week. Leading/trailing removals are not gaps; retired-site behaviour remains unverified. |

**Report tiers (owner decision, 2026-12-22).** Models keep every observed change; the tiers only control what
the report shows, and both cut-offs are dbt variables so they can be changed without reloading data.
Relative difference is `|new - old| / |old|`, so 10 to 25 is 150%. A change from 0, or to or from a blank,
has no relative difference; for `w_avg` it is a main finding.

| Tier | Default rule | In the report |
|---|---|---|
| Main finding | `w_avg` differs by more than 1% | Listed with old and new values |
| Note | `w_avg` differs by more than 0.0001% up to 1%; or `min`, `max`, `populationcoverage` differ by more than 0.0001% | Counts only |
| Noise | Differences of 0.0001% or less | Mentioned once in the method text |

The defaults are a judgment to test with prospects, not a standard. No minimum absolute difference for now.

The dbt output is aggregate-row status; trend data is retained and schema-normalised for V0/V1
drift checks but has no row-level `revised/missing/added/unchanged` model until a valid key is verified.

### Historical test dataset

V0/V1 imports the 13 local Wayback aggregate captures and 18 trend captures as `source=wayback`.
It also uses the owner’s 7 December 2026 aggregate/trend copies as a latest local hand-check. This
tests schema flip-flops, 213,050 aggregate rows with observed value changes, 1,323 disappearing
aggregate keys, 11 disappearing trend location/measure candidates and identical-hash reruns without
waiting for a live PHAC change. Internet Archive dates are capture dates, not verified PHAC publish
times.

## 3. Technology rationale, stable versions and conflicts

Versions were verified on 2026-12-11 from official release pages, PyPI metadata or vendor documentation
and are the intended pins. Compatibility is rechecked when lock files are created (G3 plan).

| Component | Pin | Rationale |
|---|---|---|
| Python | [3.14.11](https://www.python.org/downloads/release/python-31411/) | Latest 3.15.3 is excluded by Airflow 3.4.1 (`!=3.15.*`); 3.14 is the newest version all candidates support ([Airflow](https://pypi.org/project/apache-airflow/), [dbt-core](https://pypi.org/project/dbt-core/)). |
| Airflow | [3.4.1](https://pypi.org/project/apache-airflow/) (Helm chart version pinned at G3) | Orchestrator: schedule, retries, backfill, Kubernetes execution. [Tested with](https://airflow.apache.org/docs/apache-airflow/stable/installation/prerequisites.html) Python 3.11-3.14, PostgreSQL 14-18, Kubernetes 1.31-1.37. |
| dbt Core | [dbt-core 1.12.8](https://pypi.org/project/dbt-core/) | Tested SQL models; run as a plain command in our image, no Airflow add-on package. dbt OSS 2.0.15 is a newer, Rust-based line; recorded in the backlog, not adopted. |
| PostgreSQL | 18.x (patch pinned at G3; [support policy](https://www.postgresql.org/support/versioning/)) | 19.0 exists but is outside Airflow's tested range (14-18); one in-cluster database serves Airflow metadata and our data. |
| Object storage | V0/V1: local directory. K8s demo: [SeaweedFS 4.57](https://github.com/seaweedfs/seaweedfs/releases) (Apache 2.0). AWS: S3 | Documented PutObject/GetObject/HeadObject/ListObjectsV2 and conditional writes, official Helm chart. All behind one S3-style code layer. |
| Docker / GHCR | Docker Engine [29.10.2](https://docs.docker.com/engine/release-notes/29/) | One immutable image tagged with the commit for Actions, k3s and EKS. |
| kind / k3s | kind [v0.33.0](https://github.com/kubernetes-sigs/kind/releases/tag/v0.33.0); k3s [v1.37.3+k3s1](https://github.com/k3s-io/k3s/releases/tag/v1.37.3%2Bk3s1) | Repeatable local Kubernetes; one used per run. |
| Terraform | [v1.17.3](https://github.com/hashicorp/terraform/releases/tag/v1.17.3) | Rebuild and verified destroy of the short AWS environment. |
| Kubernetes / EKS | Kubernetes [v1.37.4](https://github.com/kubernetes/kubernetes/releases/tag/v1.37.4); EKS 1.37 [standard support](https://docs.aws.amazon.com/eks/latest/userguide/kubernetes-versions.html) to 2027-12-01 | Same version locally and on EKS, inside Airflow's tested range, no extended-support surcharge. |
| Prometheus / Grafana | [v3.17.0](https://github.com/prometheus/prometheus/releases/tag/v3.17.0); [v13.4.0](https://github.com/grafana/grafana/releases/tag/v13.4.0) | Standard metrics and a visual learning surface. |

**Changes from the G0 stack, for approval at G2.** Dagster is replaced by Airflow, because Airflow is the
more common orchestrator (8 of 14 postings in the check below, Dagster 0). MinIO is replaced by SeaweedFS because
the MinIO community repository was archived on 2026-04-25 ([source](https://github.com/minio/minio/releases)).
Everything else is unchanged.

**Rejected alternatives.** Dagster (fewer postings; Airflow chosen). RustFS (S3 support documented only as a
"tested subset"; conditional-write behaviour confirmed only by a user issue). Garage (AGPLv3, no versioning). dbt OSS 2.0
(newer, less proven; backlog). Cosmos/dbt-in-Airflow packages (extra layer). DuckDB as the main database (it is the lean
alternative and would drop the PostgreSQL practice). RDS and a NAT gateway (cost, unnecessary for a short lab).
Spark/Databricks/Snowflake (the owner already has production experience; the data is 8.7 MB). Web dashboard and TypeScript (out of scope).

**Posting check (reference only; not further scope).** A search of 14 current senior data/platform/MLOps postings for
Toronto or Canada-remote roles found AWS in 13, Terraform in 9, dbt in 8, Airflow in 8, Kubernetes/EKS in 7, Docker in 5,
PostgreSQL in 2 and Dagster, Prometheus, Grafana in 0. Limits: no employer page showed a posting date (all UNVERIFIED),
several employers are large rather than small/medium, and the keyword counts are the search tool's own, not hand-verified.
Spark, Databricks and Snowflake appear often; they are deliberately not added.

## 4. GitHub platform-limit verification

| Claim | Result | Official evidence |
|---|---|---|
| Scheduled workflow inactivity | **Resolved:** public-repository schedules are disabled after 60 days without repository activity. The wording is public-repository-specific. | [Events that trigger workflows](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows) |
| Workflow commits count as activity | **Unresolved:** GitHub does not define what activity counts. Do not rely on a workflow-authored heartbeat commit; monitor and test re-enabling. | [Disable/enable workflows](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/disable-and-enable-workflows) |
| Minimum schedule interval | **Resolved:** five minutes. The project remains at six hours during discovery and daily normally. | [Events that trigger workflows](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows) |
| Default GHCR visibility | **Resolved:** a first-published package defaults to private; linking it to a repository does not inherit repository visibility. Package visibility must be set to public and checked logged out. | [Container registry](https://docs.github.com/en/packages/working-with-a-github-packages-registry/working-with-the-container-registry) |
| Public package/artifact quota | **Resolved in part:** public GitHub Packages usage is free. GitHub explicitly lists private-repository Actions artifact and Packages quotas, but gives no standalone public-artifact quota. | [GitHub Packages billing](https://docs.github.com/en/billing/concepts/product-billing/github-packages), [Actions billing](https://docs.github.com/en/billing/concepts/product-billing/github-actions) |
| Private-repository limits | **Resolved for Actions/Packages:** Free plans show 500 MB artifact storage and 1 GB monthly package transfer; standard-runner compute is billed from the included plan allowance. Git repository object-storage limits remain **UNVERIFIED** and raw size must be monitored. | [Actions limits](https://docs.github.com/en/actions/reference/limits), [GitHub Packages billing](https://docs.github.com/en/billing/concepts/product-billing/github-packages) |

Artifacts are therefore short-lived and small, never raw snapshots. The private companion uses Git
storage for its raw history, while the workflow disables large runners and package visibility is
explicit. If the repository approaches its storage threshold, stop and propose a documented G2 change
rather than silently publishing or deleting immutable snapshots.

## 5. Cost estimate

| Component | Dev/test monthly | Post-development monthly | Verification |
|---|---:|---:|---|
| Local PostgreSQL, dbt, Airflow, Prometheus, Grafana and SeaweedFS | US$0 incremental | US$0 when off | Existing owner hardware; electricity excluded |
| Public GitHub Actions, GHCR and public packages | US$0 for standard runners/public packages | US$0 while public | [Actions billing](https://docs.github.com/en/billing/concepts/product-billing/github-actions), [Packages billing](https://docs.github.com/en/billing/concepts/product-billing/github-packages) |
| Private companion GitHub repo | US$0 within the plan allowance; storage risk | US$0 within the plan allowance | Capture growth is measured in V0; git-repository quota unverified |
| EKS standard control plane, 1–2 days | US$2.40–4.80 | US$0 after verified destroy | [AWS EKS pricing](https://aws.amazon.com/eks/pricing/): US$0.10/cluster-hour in standard support |
| EKS worker EC2, EBS, public IPv4 and traffic | Rough allowance US$5–14/run | US$0 after verified destroy | Amount **UNVERIFIED** until region/instance plan exists at G4 |

The short-run budget reserve is US$8–19, below the US$21 dev/test cap. The plan must stop if `terraform
plan` plus the cost check exceeds that cap. Normal post-development operation is local/off or GitHub
only and is expected to remain below US$7; this excludes owner hardware and any later GitHub plan
charge. No NAT gateway or managed database is planned.

## 6. Risks and sequence

Key risks are dataset licence/partner rights (blocks all publication), trend schema drift and no
proven trend key, retired-site semantics, GitHub schedule inactivity, private raw-repository growth,
SeaweedFS S3 behaviour on small disks (default volume size 30 GB) and Airflow Helm chart complexity, and accidental AWS leftovers. "Observed change" is the only historical
value label unless a cause is independently verified.

The required Modified-C vertical slice is:

1. **V0 Python → PostgreSQL:** fetch, hash, profile, immutable raw storage, historical imports and schema handling.
2. **V0/V1 dbt:** current/history/revisions/gaps and synthetic plus historical tests.
3. **V1 Airflow:** one DAG, a schedule and one backfill.
4. **V1 Docker/CI:** one image, tests, GHCR publication and explicit public visibility.
5. **V2 local Kubernetes:** Airflow (official Helm chart) on k3s/kind, failure recovery, then Prometheus.
6. **V2 short AWS/Terraform:** EKS/S3 plan, G4 approval, one- or two-day run and verified destroy.

If setup prevents end-to-end data flow for more than about six hours, defer **Grafana first, then
SeaweedFS**, to V2.5; neither is cut. Local Kubernetes and AWS evidence remain separate. A deliverable
that runs more than about ten hours over plan stops for a scope-deferral proposal that preserves the
vertical slice.

## G2 decision requested

This package documents the design and does not authorise cloud spend or publication. Approval of
`APPROVED: G2` permits Package 3 planning, followed by V0 implementation one task at a time.
