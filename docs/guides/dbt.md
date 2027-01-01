# dbt guide

How the SQL models compare versions of the PHAC file, for anyone who wants to read, check or change them. The rules themselves are in the [design](../design.md#comparison-rules); this guide shows how the code applies them. All examples use made-up data.

---

## 1. Where dbt sits in the pipeline

`drainlog-ca` separates **ingestion** from **modelling**:

1. **Python CLI (`src/drainlog/`)** downloads CSVs, hashes bytes, validates known headers, and loads immutable text rows into PostgreSQL schema `raw`.
2. **dbt Core (`dbt/`)** reads `raw` (never writes to it), cleans and normalises values into `staging` views, and builds comparison tables in `marts`.
3. **The report** reads the `marts` tables to produce dated HTML and Markdown files.

Why split it this way? If a comparison rule or tier threshold changes later, you re-run `make dbt` without re-downloading or re-loading any raw CSVs.

---

## 2. Lineage map (how every file connects)

```mermaid
flowchart LR
    subgraph RAW["PostgreSQL: raw schema (read-only, written by drainlog load)"]
        RS["raw.snapshots"]
        RC["raw.captures"]
        RA["raw.aggregate_rows"]
        RT["raw.trend_rows"]
    end

    subgraph MACROS["dbt/macros/ (shared SQL helpers)"]
        MC["cleaning.sql<br/>trimmed_text, number_pattern,<br/>normalised_number"]
        MV["versioning.sql<br/>aggregate_versions,<br/>compare_adjacent_versions"]
        MS["generate_schema_name.sql<br/>verbatim staging / marts schemas"]
    end

    subgraph STAGING["PostgreSQL: staging schema (views)"]
        SA["stg_aggregate<br/>cleaned aggregate rows"]
        ST["stg_trend<br/>cleaned trend rows (stops here)"]
    end

    subgraph MARTS["PostgreSQL: marts schema (tables)"]
        MVER["versions<br/>counts per version pair"]
        MREV["revisions<br/>field-level changes + tier"]
        MSTAT["row_status<br/>added & missing keys"]
        MGAP["gaps<br/>interior missing weeks"]
        MCUR["current<br/>latest version rows"]
        MHIS["history<br/>all rows + capture span"]
    end

    subgraph TESTS["dbt/tests/ (singular SQL tests)"]
        T1["unique_aggregate_key"]
        T2["unique_revisions_key"]
        T3["unique_row_status_key"]
        T4["unique_gaps_key"]
        T5["versions_counts_match_detail"]
    end

    RA --> SA
    RT --> ST
    MC -.-> SA
    MC -.-> ST
    MC -.-> MREV

    SA --> MVER & MREV & MSTAT & MCUR & MHIS & MGAP
    RS & RC --> MVER & MREV & MSTAT & MCUR & MHIS
    MV -.-> MVER & MREV & MSTAT & MCUR
    MSTAT --> MGAP

    SA --> T1
    MREV --> T2
    MSTAT --> T3
    MGAP --> T4
    MVER & MREV & MSTAT --> T5
```

**Reading the diagram:**
- Solid arrows (`-->`) are data dependencies wired with `source()` and `ref()`. dbt uses these to build models in the right order automatically.
- Dashed arrows (`-.->`) are Jinja macros expanded into SQL at compile time. Because `versioning.sql` takes relations as arguments instead of hiding `ref()` inside the macro, dbt's dependency graph stays explicit in every model file.

---

## 3. File-by-file reference

### Configuration and connection
| File | Role |
|---|---|
| `dbt/dbt_project.yml` | Project identity, dbt version constraint (`>=1.12.0, <2.0.0`), tier variables (`main_threshold: 0.01`, `noise_threshold: 0.000001`), and default materialisation/schema per folder (`staging` = views in `staging`, `marts` = tables in `marts`). |
| `dbt/profiles.yml` | PostgreSQL connection settings. Defaults match `docker-compose.yml` (`postgres:5432`, database `drainlog`), and every field can be overridden via `DBT_PG*` environment variables (`DBT_PGHOST`, `DBT_PGPORT`, `DBT_PGUSER`, `DBT_PGPASSWORD`, `DBT_PGDATABASE`, `DBT_PGSCHEMA`). |
| `dbt/macros/generate_schema_name.sql` | Overrides dbt's default `<target_schema>_<custom_schema>` naming so models land in `staging` and `marts` rather than `analytics_staging` and `analytics_marts`. |

### Sources and models
| Model / file | Schema & type | One row per… (grain) | What question it answers |
|---|---|---|---|
| `models/staging/_sources.yml` | `raw` (external) | Loader contract | Declares the 4 `raw.*` tables and verifies their primary keys, status/dataset values, and foreign keys before any model runs. |
| `models/staging/stg_aggregate.sql` | `staging` (view) | `(snapshot_id, location, site, weekstart, measureid)` | Trims text and normalises numeric strings (`"11.0"` → `"11"`) without deciding whether anything changed. |
| `models/staging/stg_trend.sql` | `staging` (view) | `(snapshot_id, row_number)` | Trims trend rows for schema-drift checks. Deliberately stops at staging because no unique trend key is proven ([design](../design.md#file-layouts)). |
| `models/marts/versions.sql` | `marts` (table) | `pair_number` | Summary of every neighbouring version pair: capture timestamps and `added_count`, `missing_count`, `revised_count`, `unchanged_count`. |
| `models/marts/revisions.sql` | `marts` (table) | `(pair_number, location, site, weekstart, measureid, field)` | Every observed value change on `w_avg`, `min`, `max`, or `populationcoverage`, with `old_value`, `new_value`, `relative_difference`, and `tier`. |
| `models/marts/row_status.sql` | `marts` (table) | `(pair_number, location, site, weekstart, measureid)` | Keys that were `added` or `missing` between two neighbouring versions. `unchanged` rows are counted in `versions`, never stored here. |
| `models/marts/gaps.sql` | `marts` (table) | `(pair_number, location, site, weekstart, measureid)` | Missing keys that are **interior** holes in their `(location, site, measureid)` series in the newer version, classified as `single_week` or `multi_week` with `days_before` and `days_after`. |
| `models/marts/current.sql` | `marts` (table) | `(location, site, weekstart, measureid)` | Full cleaned rows of the latest version. Reads `aggregate_versions` directly so it still works when only one version exists. |
| `models/marts/history.sql` | `marts` (table) | `(snapshot_id, location, site, weekstart, measureid)` | Every loaded aggregate row joined to its snapshot's `first_captured_at`, `last_captured_at`, and `capture_count`. |

### Data tests (77 total: 72 generic in YAML + 5 singular SQL)
- **Generic tests** (`_sources.yml`, `_staging.yml`, `_marts.yml`): `not_null`, `unique`, `accepted_values`, and `relationships`.
- **Singular tests** (`dbt/tests/*.sql` — a query passes when it returns **0 rows**):
  - `unique_aggregate_key.sql`: confirms `(snapshot_id, location, site, weekstart, measureid)` has no duplicates.
  - `unique_revisions_key.sql`: confirms `(pair_number, key, field)` never fans out.
  - `unique_row_status_key.sql`: confirms a key is never both `added` and `missing` (or duplicated) in one pair.
  - `unique_gaps_key.sql`: confirms `(pair_number, key)` has at most one gap row, guarding against reversion fan-out.
  - `versions_counts_match_detail.sql`: cross-checks that `versions.revised_count`, `added_count`, and `missing_count` equal the distinct keys in `revisions` and `row_status` for every pair.

---

## 4. How the code applies the rules

The [comparison rules](../design.md#comparison-rules) define versions, keys, change size, groups and gaps. These details matter when you change the SQL:

- **Versions (`macros/versioning.sql`).** Captures are ordered by `(captured_at, snapshot_id)`, so the order is always the same.
- **Blanks stay `''`, not `NULL` (`macros/cleaning.sql`).** In SQL, `NULL = NULL` is unknown, not true. `site` is blank in many rows, so turning `''` into `NULL` would stop two versions of the same row from joining.
- **Numbers (`macros/cleaning.sql`).** Values that match `number_pattern()` are cast to `numeric`, trimmed with `trim_scale()` and turned back into text. Values such as `"n/a"` stay as trimmed text instead of failing a cast.
- **Change size (`marts/revisions.sql`).** `relative_difference` is `NULL` when a change has no size. For `w_avg` that means `main`, for the other fields `note`. Every change is stored; the group only controls how the report shows it.
- **Gaps (`marts/gaps.sql`).** Dates use `weekstart::date`, because `EpiWeek` starts again at 1 every year.

---

## 5. Worked synthetic example

This traces the fixture in `tests/test_dbt.py` (one synthetic location `Testville`, measure `covN2`, two contents `A` and `B`):

- **Captures:** `A` on June 1, `A` on June 2 (repeat), `B` on June 3, `A` on June 4 (reversion).
- **Versions:** `v1 = A (June 1)`, `v2 = B (June 3)`, `v3 = A (June 4)`. June 2 collapses.
- **Pairs:** Pair 1 (`A → B`) and Pair 2 (`B → A`).
- **What each mart produces for Pair 1 (`A → B`):**
  - `marts.versions`: `added=4, missing=5, revised=6, unchanged=2`.
  - `marts.revisions` (9 field-level rows):
    - Week 1 (`w_avg`: `99 → 100`, diff `0.01` exactly) → `note`.
    - Week 2 (`w_avg`: `100 → 102`, diff `0.0196…`) → `main`.
    - Week 3 (`w_avg`: `100 → 100.00001`, diff `~1e-7`) → `noise`.
    - Week 4 (`min`: `50 → 60`) → `note`.
    - Week 5 (`populationcoverage`: `0.5 → ""`) → `note`.
    - Week 7 (`"100"` vs `" 100.00 "`, and `site=""` row) → **0 rows** (unchanged).
    - Week 14 (all four fields `"" → value`) → `w_avg` is `main`, the other three are `note`.
  - `marts.row_status`: 4 `added` (weeks 8, 9, 13, 15) and 5 `missing` (weeks 0, 6, 10, 11, 12).
  - `marts.gaps`: week 0 is **excluded** (leading edge, no present week before it); week 6 is `single_week` (`days_before=7, days_after=7`); weeks 10–12 are `multi_week`.
  - `marts.current`: 13 rows from `v3` (`content_a`).
  - `marts.history`: 25 rows total (`content_a` has `capture_count=3`, `content_b` has `capture_count=1`).

---

## 6. Build and try a different limit

Load some captures first ([README](../../README.md#run-it-yourself)). `make dbt` builds all models and runs all data tests. To try another limit without editing any file:

```sh
make dbt
docker run --rm --network drainlog_default drainlog:test \
  dbt build --project-dir /app/dbt --vars '{"main_threshold": 0.05}'
```

This rebuilds the tables with the new limit. The report text still says 1%. Run `make dbt` again to go back. To test a code change, see [CONTRIBUTING.md](../../CONTRIBUTING.md#set-up-and-check).

**Where build artifacts go:** in the container, `Dockerfile` sets `DBT_PROFILES_DIR=/app/dbt`, `DBT_TARGET_PATH=/tmp/dbt/target`, and `DBT_LOG_PATH=/tmp/dbt/logs` so compiled SQL and logs stay writable for the unprivileged `drainlog` user and never pollute the repo or image. Locally, `dbt/target/`, `dbt/logs/`, `dbt/dbt_packages/`, and `dbt/.user.yml` are gitignored and dockerignored.

---

## 7. New to dbt?

The [dbt introduction](https://docs.getdbt.com/docs/introduction) explains models, sources, tests and `ref()`.
