# Brief: test the revision hypothesis with Internet Archive captures

**Status:** quick validation, owner-requested 2026-12-10. Not the design. Time cap: about 3 hours; if it grows, stop and report. Work in `/Users/serhiizamrii/Projects/CWFRM` (repo `drainlog-ca`). Read `.github/copilot-instructions.md` and `docs/STATE.md` first.

## Question
Does PHAC change values it already published? Hypotheses to rate each as **supported / not supported / inconclusive**:
- H1: values for past weeks (same site, virus/measure, week) change between versions of `wastewater_aggregate.csv`.
- H2: previously published rows disappear.
- H3: `wastewater_trend.csv` or the aggregate shows a visible publish cadence in capture dates (coarse only: capture time is not publish time).

## Data
1. **Internet Archive captures.** List them yourself (don't trust these numbers; checked on 2026-12-10):
   `http://web.archive.org/cdx/search/cdx?url=health-infobase.canada.ca/src/data/wastewater/wastewater_aggregate.csv&output=json&fl=timestamp,digest,length,statuscode` (13 captures, 2024-08 to 2026-11) and the same for `wastewater_trend.csv` (19 captures). Raw bytes: `http://web.archive.org/web/<timestamp>id_/<original URL>`. One download was tested (2024-11-23 aggregate: HTTP 200, text/csv, about 4.5 MB, 35,027 lines).
2. **Owner's local copies**, downloaded from PHAC on 2026-12-07 (aggregate 10:18, trend about 10:26), in the gitignored `data/raw/` (filenames say `_20261203`; the owner's date is the true one).
Download sequentially with a pause of at least 2 seconds, a User-Agent naming the project and https://github.com/SergioDreamer/drainlog-ca, and cache in `data/wayback/` (gitignored). Wayback's own terms of use are unverified. Keep throwaway scripts in `data/analysis/` (gitignored).

## Method (don't assume a key; profile first)
- Profile columns of each capture (the 2024 and 2026 files both start with `Location,site,city,province,country,EpiYear,EpiWeek,weekstart,measureid,w_avg,min,max,populationcoverage,pruid`; check all captures for column changes). Find and prove a candidate unique key; report if none exists.
- Normalise formatting-only differences (e.g. `11.0` vs `11`) before comparing, and say what you normalised.
- Compare consecutive captures. Classify differences as: new weeks appended (normal), changed values on older weeks (revision), removed rows, schema/format changes, site renames. Quantify per capture pair.
- Starting hint, **verify, don't assume**: Alberton / covN2 / weekstart 2022-10-30 has `w_avg` 2.167 in the 2024-11-23 capture and 3.375 in the 2026-12-07 file. The cause is unknown (revision, method or normalisation change, a different row, etc.).
- Check each capture for truncation (size and row count against neighbours).

## Output
`docs/hypothesis-test.md`, at most 2 pages, plain language, define terms once: capture table, answer per hypothesis with numbers, 2-3 examples identified by key (site, measure, week) and direction/size of change, limits, and what is unverified. **Put actual data values in the gitignored `data/analysis/examples.csv`, not in the doc**: the repo is public and data licence is unchecked until G1. Add a note for the owner to confirm each example by hand on the PHAC page or file. Add a one-line backlog entry for anything out of scope.

## Rules
No data committed, nothing published, no push. Update `docs/STATE.md`. Report: what changed, what was verified (commands and results), what is unverified.
