# Design

How Drainlog works, the rules it uses to compare files, and why it is built this way. To run it, see
the [operating guide](guides/operating.md).

## Scope

In scope: `wastewater_aggregate.csv` (weekly values per place and virus measure) and
`wastewater_trend.csv` (the current trend), published by PHAC on its
[wastewater dashboard](https://health-infobase.canada.ca/wastewater/). Drainlog saves both files,
compares the aggregate file, finds missing weeks and old data, and publishes dated reports.

Out of scope: see "Not planned" in the [roadmap](roadmap.md#not-planned).

## How it works

```mermaid
flowchart LR
    PHAC["PHAC CSV files"] --> FETCH["drainlog fetch"]
    OLD["Historical copies<br/>Internet Archive"] --> IMPORT["drainlog import"]
    FETCH --> STORE["Private store<br/>raw files, manifests, fetch log"]
    IMPORT --> STORE
    STORE --> LOAD["drainlog load"]
    LOAD --> RAW["PostgreSQL<br/>raw schema"]
    RAW --> DBT["dbt models<br/>versions, revisions, gaps"]
    DBT --> REPORT["drainlog report<br/>HTML or Markdown"]
    REPORT --> PAGE["Public page"]
    PHAC --> META["Scheduled public workflow"]
    META --> LOG["Public log<br/>time, hash, size, headers"]
```

1. **Fetch.** Downloads the two files one after the other, with a User-Agent that links to this
   repository. It asks the server whether a file has changed, but trusts only the SHA-256 hash of the
   content: PHAC's `ETag` differed between two requests for identical bytes.
2. **Store.** Each distinct content is saved once and never edited.
3. **Load.** Copies known file layouts into PostgreSQL as text. Unknown layouts are rejected and
   counted. The database can be rebuilt from the store at any time.
4. **Compare.** dbt builds the comparison tables. The [dbt guide](guides/dbt.md) describes each one.
5. **Report.** Reads only those tables. The same database, date and settings give identical bytes.

Airflow can run these steps every day, but nothing depends on it.

## Stored files

```text
raw/{dataset}/{YYYYMMDDTHHMMSSZ}--{sha256}.csv
manifests/{dataset}/{sha256}.json
fetch-log.jsonl
```

The manifest records the source address, capture time, hash, size, HTTP status, response headers and
file layout. Fetching identical content adds a line to the log and no new file, so a rerun is safe.

Raw PHAC files stay outside this repository. [DATA_LICENSE.md](../DATA_LICENSE.md) explains why and
what may be published.

## File layouts

**Aggregate file.** 14 columns: `Location, site, city, province, country, EpiYear, EpiWeek,
weekstart, measureid, w_avg, min, max, populationcoverage, pruid`.

**Trend file.** 12 columns until `weekStart` was added in August 2025, 13 since then. Two columns
switch between the names `min`/`max` and `t_low`/`t_high`. Both pairs are loaded into the same
lower and upper columns, and the original names are kept. PHAC's data dictionary defines the two
pairs differently, but files captured four days apart carry almost the same values under both names.
Whether they mean the same thing is unresolved. The trend file is saved but not compared, because no
unique key is proven ([evidence](hypothesis-test.md#limits-and-unverified-items)).

## Comparison rules

These rules apply to the aggregate file. The code, the reports and the guides all follow this section.

**Version.** One distinct published content, not one download. Repeated captures of the same bytes
count as one version. If the content changes and then changes back (A, B, A), that is a new version.
Each version is compared with the one captured before it.

**Key.** `(Location, site, weekstart, measureid)`. It was unique in all 14 versions of the
[historical test](hypothesis-test.md).

**Equal values.** Text is trimmed, and numbers are compared exactly, so `11` equals `11.0`.

**Result for each key:**

| Result | Meaning |
|---|---|
| Revised | The key is in both versions, and `w_avg`, `min`, `max` or `populationcoverage` differs |
| Missing | The key is in the older version only. The reports say "disappeared" |
| Added | The key is in the newer version only |
| Unchanged | The key is in both versions and the four values are equal. These rows are counted, not stored |
| Gap | A missing week inside a series: the newer version still has the same place, site and measure both before and after it |

A gap is `single_week` when both neighbouring weeks are exactly seven days away. Otherwise it is
`multi_week`. Weeks missing from the start or end of a series are not gaps.

**Size of a change.** Counted from the old value: `|new - old| / |old|`, so 10 to 25 is 150%. There is
no size when the old value is 0, or when either value is blank or not a number.

**Groups by size** (called `tier` in the code and the Markdown report):

| Group | Rule | In the reports |
|---|---|---|
| Main | `w_avg` changed by more than 1%, or changed and has no size | Listed with old and new values: all on the HTML page, the 50 largest in Markdown |
| Note | Every other change, including a `w_avg` change of exactly 1% | Counted; listed on the HTML page |
| Noise | Any field changed by 0.0001% or less | Counted only |

The limits are a judgement, not a standard. They are dbt variables (`main_threshold` and
`noise_threshold`), so you can try others without reloading data. The report
text always says 1%, so use another limit only to explore the tables.

**Old data.** A report calls the data stale when no new content has been seen for more than 10 days.

## Technology

| Part | Version | Why |
|---|---|---|
| Python | 3.14 | The newest version that Airflow and dbt both supported when it was chosen |
| PostgreSQL | 18 | Holds the history; inside Airflow's [tested range](https://airflow.apache.org/docs/apache-airflow/stable/installation/prerequisites.html) |
| dbt Core | 1.12 | SQL models with built-in tests. The 2.x line is a separate, newer product and is not used |
| Airflow (optional) | 3.4.1 | Daily runs, retries and reruns for past days |
| Docker, GitHub Actions | | One image for local use, CI and collection |

Exact versions are in `pyproject.toml`, `uv.lock`, the `Dockerfile` and the Compose files. The
[README](../README.md#why-this-stack) explains why the stack is heavier than the job needs.

Airflow starts the project image through the Docker socket, which gives it control of the host. Use
it only as the [operating guide](guides/operating.md#daily-run-with-airflow-optional) describes.

## Scheduled collection

Two GitHub Actions workflows fetch the files twice a day. A private repository keeps the raw files.
This repository keeps a public log without any file content, as independent evidence of what was
fetched and when. Each workflow writes only to its own repository, so neither needs a personal token.

- A rejected response fails the run. The private workflow keeps it as evidence.
- Only a successful fetch counts as fresh.
- GitHub can start scheduled runs hours late or
  [drop them](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows),
  and turns schedules off after 60 days without activity in a public repository. The log therefore
  shows when a file was fetched, not when PHAC published it.

## Terms

- **Capture:** one copy of a file at one time, taken by Drainlog or by an archive. **Snapshot:** the saved content.
- **Observed change:** a value differs between two versions. The cause is unknown unless PHAC
  confirms it.
- **Hash (SHA-256):** a fingerprint of a file. The same content always has the same hash.
- **Series:** all weeks for one place, site and virus measure.
