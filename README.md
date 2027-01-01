# Drainlog

Canada's public wastewater numbers can change after they are published. Drainlog keeps dated copies
of two files from the Public Health Agency of Canada (PHAC) and shows what changed from one copy to
the next.

**[Open the report](https://sergiodreamer.github.io/drainlog-ca/)**. It runs in the browser, with
nothing to install.

For example, between the copies saved on 17 and 23 December 2026, 680 of about 65,000 rows changed.
In 113 of them the weekly average moved by more than 1%, all in the weeks of 29 November and
6 December ([report of 29 December 2026](reports/report-2026-12-29.md)).

## Who it could help

Anyone who reuses these files and needs to know whether past numbers moved: public-health analysts,
researchers, journalists and community groups. With the report you can:

- see the old and new value of every change above a small rounding threshold;
- filter by province, place, virus measure, direction and size, and download the result as CSV;
- find weeks that disappeared from a series;
- check how old the newest data was on the report date.

If you use this data and something is missing or wrong,
[open an issue](https://github.com/SergioDreamer/drainlog-ca/issues).

## What to keep in mind

- **A change is not an error.** PHAC says it may update the latest reported week as new data arrives.
  It sometimes updates older data too, for example after a laboratory method changes, and publishes its
  own [list of data changes](https://health-infobase.canada.ca/wastewater/technical-notes.html).
  Drainlog does not match its findings against that list yet, so it does not know the cause of a
  change or say which value is better.
- **Dates are capture dates.** They show when a copy was saved, not when PHAC published it.
- **The public page is a fixed copy,** updated by hand. Its date is at the top.
- **Only one file is compared.** `wastewater_aggregate.csv` is compared row by row.
  `wastewater_trend.csv` is saved but not compared, because its rows have no proven unique key.
- **This is not health advice,** and it does not interpret virus levels.

Drainlog is independent. It is not affiliated with or endorsed by PHAC.

## Run it yourself

You need Git, Docker and `make`. These commands save today's files, load them into a local PostgreSQL
database and write a report to `reports/local/`:

```sh
git clone https://github.com/SergioDreamer/drainlog-ca && cd drainlog-ca
make build up
mkdir -p data/store reports/local
drainlog() {
  docker run --rm --user "$(id -u)" --network drainlog_default -v "$PWD/data/store:/store" \
    -v "$PWD/reports/local:/out" \
    -e DRAINLOG_DB_URL=postgresql://drainlog:drainlog-dev@postgres:5432/drainlog drainlog:dev "$@"
}
drainlog fetch --store /store
drainlog load --store /store
make dbt
drainlog report --format html --out /out
```

Open the new `.html` file in `reports/local/` in a browser. The first run has one copy, so there is
nothing to compare yet. Once PHAC has updated the file, run the last four commands again. In a new
terminal, define `drainlog` again first. Captured files are not shared here; see
[DATA_LICENSE.md](DATA_LICENSE.md).

The [operating guide](docs/guides/operating.md) covers every command, historical imports, daily runs
and scheduled collection.

## Why this stack?

The job is small: compare two public CSV files over time. A scheduled script and DuckDB could do it.
I chose PostgreSQL, dbt and Airflow partly to get deeper hands-on experience with them. Airflow is
optional. If people come to rely on Drainlog, I'm open to simplifying it.

## Learn more

- [Design](docs/design.md): how it works and the exact comparison rules
- [Historical test](docs/hypothesis-test.md): what 14 copies from 2024 to 2026 showed
- [dbt guide](docs/guides/dbt.md): the data models, with a worked example
- [Roadmap](docs/roadmap.md) and [changelog](CHANGELOG.md)
- [Contributing](CONTRIBUTING.md)

## Licence

The code is under the [Apache License 2.0](LICENSE). PHAC data is not covered by it and is for
non-commercial use only; see [DATA_LICENSE.md](DATA_LICENSE.md).
