# Historical test: do published values change?

Result: yes. This test ran in December 2026, before the reports existed, and compared historical copies
of the two PHAC files. It asked three questions: do past values change (H1), do published rows
disappear (H2), and do capture dates show a regular publishing schedule (H3)?

## Terms

**Capture** is defined in the [design](design.md#terms). Here, all but the last copy of each file were saved by the Internet Archive. A capture date is not a confirmed PHAC publication time. Values were compared with the "equal values" rule in the [design](design.md#comparison-rules).

## Data checked

| CSV | Wayback captures | Capture dates | Rows in earliest capture | Rows in latest capture |
|---|---:|---|---:|---:|
| `wastewater_aggregate.csv` | 13 | 2024-08-23 to 2026-11-18 | 30,893 | 64,102 |
| `wastewater_trend.csv` | 18 | 2024-08-23 to 2026-12-04 | 236 | 335 |

Copies of both files downloaded directly from PHAC on 2026-12-07 were included as the latest versions. The latest archived trend file and that copy had the same size and row count.

All 14 aggregate captures had the 14-column header `Location,site,city,province,country,EpiYear,EpiWeek,weekstart,measureid,w_avg,min,max,populationcoverage,pruid`; no aggregate schema/column change was found. Trend headers changed from 12 columns to 13 columns in 2025-08, with `weekStart` added. Its later files alternated between `min/max` and `t_low/t_high` fields. Four aggregate captures and one trend capture needed gzip decompression. All captures opened as CSV with complete-width rows.

## Answers

- **H1 — supported.** The aggregate key `Location + site + weekstart + measureid` had no duplicate rows in any of the 14 aggregate versions tested. Across 13 consecutive capture pairs, 213,050 rows for weeks before the older capture changed at least one of `w_avg`, `min`, `max`, or `populationcoverage`. This count includes large, concentrated changes between 2026-06-10 and 2026-07-12 and 2026-07-12 and 2026-09-02. Formatting-only differences were normalised; cause is unknown.
- **H2 — supported.** Across consecutive aggregate pairs, 1,323 `(Location, site, weekstart, measureid)` keys disappeared. Most disappeared in the first 2024-08 to 2024-11 pair (1,275 keys), mainly British Columbia weeks in 2022. A later aggregate pair removed 32 Yukon keys, and another removed 15 COVID covN2 keys, with no sign that a site was renamed. One Montreal South key disappeared in the second pair. Across consecutive trend pairs, 11 `(Location, measureid)` keys disappeared.
- **H3 — inconclusive.** Capture dates do show irregular clustering rather than a uniform archive crawl: aggregate intervals ranged from 31 to 264 days; trend intervals ranged from 5 to 128 days. These are capture intervals, not proven publication times, and sparse Internet Archive coverage can create gaps.

## Examples

Three examples that can be checked against the archived copies:

1. **Alberton / covN2 / 2022-10-30:** `w_avg` increased between 2024-11-23 and the 2026-12-07 copy.
2. **Nova Scotia / rsv / 2022-10-23:** `w_avg` increased by about 0.00104 between 2024-08-23 and 2024-11-23.
3. **Prince Edward Island / covN2 / 2024-11-10:** `w_avg` increased by about 0.00102 between 2025-11-13 and 2025-12-17.

The direction or size of a change does not show why it happened.

## Limits and unverified items

- **Size of the changes:** the 213,050 count treats any difference in value as a change. For 125,825 of those rows (59%), every differing field is within one part in a million (62,033 within one part in a billion). 485 fall between that and 0.1%, and 86,740 (41%) exceed 0.1%. The cause of the very small differences is unknown. The two large concentrated changes noted under H1 are almost entirely this kind: of about 53,000 changed `w_avg` values in each, only 123 and 50 exceed 1%. Quote the total only together with this split.
- Internet Archive captures, not official publication logs, establish the sequence.
- No candidate unique key was proven for the trend file in every capture; `(Location, measureid)` found three duplicates in 2024-12-12.
- A change may reflect revised values, processing/method changes, site or measure definitions, or a capture gap. No cause was assigned.
- `populationcoverage` and threshold fields need a separate semantic check.
- No file looked cut short: every header and row was complete. The file sizes listed by the Internet Archive were not used as proof.
- The terms for PHAC data are covered in the [licence review](licence-review.md). The Internet Archive's own terms of use were not reviewed.

