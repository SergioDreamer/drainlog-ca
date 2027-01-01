# Instructions for coding assistants

Drainlog saves dated copies of two public PHAC wastewater CSV files, compares neighbouring copies and
publishes a report of what changed. Its readers are people who reuse that data. Keep the basic path
(fetch, load, compare, report) simple; everything else is optional.

Read [CONTRIBUTING.md](../CONTRIBUTING.md) first. Its checks and rules apply to every change.

## Layout

| Path | What it holds |
|---|---|
| `src/drainlog/` | Python command line tool: fetch, import, load, report |
| `src/drainlog/templates/report.html` | The interactive report page |
| `dbt/` | SQL models that compare versions, and their data tests |
| `tests/` | Tests on made-up data; expected reports are in `tests/golden/` |
| `airflow/` | Optional daily run |
| `deploy/` | Publishing the page, and a template for a private collector |
| `reports/` | Published Markdown reports; `reports/local/` is ignored by Git |
| `docs/` | Design, guides, licence evidence and roadmap |

## When you change code

- Check the exact rule in [docs/design.md](../docs/design.md) before you touch a comparison, a
  threshold or a count.
- dbt reads the `raw` schema and never writes to it. Saved raw files are never edited or replaced.
- The report page must work from disk with no network requests, and must escape all text from the
  data.
- If report wording changes on purpose, regenerate the expected files with
  `DRAINLOG_UPDATE_GOLDEN=1` and check that only the wording differs.
- Versions are pinned. Do not edit `uv.lock` by hand.

## When you write text

- State only what the code, a test or a linked source supports. Don't claim users, demand or health
  effects.
- Keep each fact in one document and link to it from the others.
- Use plain, short English.
