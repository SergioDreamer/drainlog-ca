# Changelog

Changes that matter to people who use Drainlog or its reports.

## January 2027

- The interactive report is easier to use on a phone. The details of a change open in place of the
  selected record, most filters fold away, and the tables and tabs fit the screen width.
- Documentation rewritten for readers of the report and for contributors. Every comparison rule is
  now in one place, [docs/design.md](docs/design.md#comparison-rules).

## December 2026

### Changed

- The size of a change is now counted from the old value: `|new - old| / |old|`. Before, the Markdown
  report and the data models divided by the larger value. In the 16 comparisons on record, 16 weekly
  averages moved from the smaller group to the group above 1%. The Markdown report of 29 December was
  regenerated: its counts are the same, but its percentages and the order of its largest changes
  differ.

### Added

- **Public page:** the interactive report is published at
  <https://sergiodreamer.github.io/drainlog-ca/>.
- **Interactive HTML report:** every version compared with the one before it, with filters, a detail
  panel, CSV download and coverage by week.
- **Link to PHAC's own list of data changes** in both reports.
- **Scheduled collection:** two workflows fetch the files twice a day. Only metadata is public.
  `drainlog check-fresh` reports when the last successful fetch is too old.
- **Public container image** for each commit on `main`.
- **Optional daily run** with Airflow in Docker Compose, including reruns for past days.
- **Markdown report** and the `drainlog captures` listing. First published report:
  [29 December 2026](reports/report-2026-12-29.md).
- **Licences:** Apache License 2.0 for the code, and [DATA_LICENSE.md](DATA_LICENSE.md) with its
  [evidence](docs/licence-review.md) for PHAC data.
- **Data models** in dbt: versions, changes, missing weeks, latest data and full history.
- **First version of the command line tool:** fetch, import historical copies, describe and load.
