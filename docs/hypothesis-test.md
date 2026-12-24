# Revision Hypothesis Test

## Terms

In this report, a **capture table** is a snapshot of one PHAC CSV observed on a specific Internet Archive capture date. “Changed” means a value differed after trimming text whitespace and normalising numbers such as `11.0` to `11`. A capture is not a confirmed PHAC publish time.

## Data checked

| CSV | Wayback captures | Capture dates | Rows in earliest capture | Rows in latest capture |
|---|---:|---|---:|---:|
| `wastewater_aggregate.csv` | 13 | 2024-08-23 to 2026-11-18 | 30,893 | 64,102 |
| `wastewater_trend.csv` | 18 | 2024-08-23 to 2026-12-04 | 236 | 335 |

The owner’s 2026-12-07 local aggregate/trend copies were also included as the latest versions. The latest trend capture and local trend were the same size and row count.

All 14 aggregate captures had the 14-column header `Location,site,city,province,country,EpiYear,EpiWeek,weekstart,measureid,w_avg,min,max,populationcoverage,pruid`; no aggregate schema/column change was found. Trend headers changed from 12 columns to 13 columns in 2025-08, with `weekStart` added. Its later files alternated between `min/max` and `t_low/t_high` fields. Four aggregate captures and one trend capture needed gzip decompression. All captures opened as CSV with complete-width rows.

## Answers

- **H1 — supported.** The aggregate key `Location + site + weekstart + measureid` had no duplicate rows in any of the 14 aggregate versions tested. Across 13 consecutive capture pairs, 213,050 rows for weeks before the older capture changed at least one of `w_avg`, `min`, `max`, or `populationcoverage`. This count includes large, concentrated changes between 2026-06-10 and 2026-07-12 and 2026-07-12 and 2026-09-02. Formatting-only differences were normalised; cause is unknown.
- **H2 — supported.** Across consecutive aggregate pairs, 1,323 `(Location, site, weekstart, measureid)` keys disappeared. Most disappeared in the first 2024-08 to 2024-11 pair (1,275 keys), mainly British Columbia weeks in 2022. A later aggregate pair removed 32 Yukon keys, and another removed 15 COVID covN2 keys, with no matching site-renaming signature found. Across consecutive trend pairs, 11 `(Location, measureid)` keys disappeared.
- **H3 — inconclusive.** Capture dates do show irregular clustering rather than a uniform archive crawl: aggregate intervals ranged from 31 to 264 days; trend intervals ranged from 5 to 128 days. These are capture intervals, not proven publication times, and sparse Internet Archive coverage can create gaps.

## Examples

The private [examples.csv](../data/analysis/examples.csv) contains exact values. Three keys are enough to hand-check:

1. **Alberton / covN2 / 2022-10-30:** `w_avg` increased between 2024-11-23 and the 2026-12-07 local file.
2. **Nova Scotia / rsv / 2022-10-23:** `w_avg` increased by about 0.00104 between 2024-08-23 and 2024-11-23.
3. **Prince Edward Island / covN2 / 2024-11-10:** `w_avg` increased by about 0.00102 between 2025-11-13 and 2025-12-17.

The owner should confirm each example by hand on the PHAC page or downloaded file. A direction or size result is not proof of the correction process.

## Limits and unverified items

- **Size of the changes (V0 check, 2026-12-22):** the 213,050 count treats any difference in value as a change. For 125,825 of those rows (59%), every differing field is within one part in a million (62,033 within one part in a billion). 485 fall between that and 0.1%, and 86,740 (41%) exceed 0.1%. The cause of the very small differences is unknown. The two large concentrated changes noted under H1 are almost entirely this kind: of about 53,000 changed `w_avg` values in each, only 123 and 50 exceed 1%. Quote the total only together with this split.
- Internet Archive captures, not official publication logs, establish the sequence.
- No candidate unique key was proven for the trend file in every capture; `(Location, measureid)` found three duplicates in 2024-12-12.
- A change may reflect revised values, processing/method changes, site or measure definitions, or a capture gap. No cause was assigned.
- `populationcoverage` and threshold fields need a separate semantic check.
- No capture showed a clear truncation pattern: no header failure or malformed row width, but raw CDX lengths are compressed/encoding-dependent and neighbours must be rechecked.
- Wayback terms of use and dataset-specific PHAC licence remain unverified.

