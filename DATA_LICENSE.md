# Data licence and terms of use

This file explains which terms apply to what in this repository. It covers two different things that
are easy to confuse: **the code**, and **the Government of Canada data the code processes**.

This is a statement of the terms we rely on, not legal advice. The evidence behind every claim here
is in [`docs/licence-review.md`](docs/licence-review.md), with links, quoted wording and the
date each source was checked.

## 1. Summary

| What | Terms |
|---|---|
| The source code in this repository | The [Apache License 2.0](LICENSE) |
| PHAC wastewater data, and anything derived from it | **Not** covered by the code licence. Governed by the Government of Canada Terms and Conditions, for non-commercial use only |
| Reports published by this project | Contain material reproduced from PHAC under those terms; see section 5 |

## 2. Code licence

The code in this repository is licensed under the [Apache License 2.0](LICENSE), copyright 2026
Serhii Zamrii. The licence text is the Apache Software Foundation's, with the appendix copyright line
filled in.

## 3. PHAC data is not covered by the code licence

The data this project collects and analyses is published by the **Public Health Agency of Canada**:

- `wastewater_aggregate.csv` — <https://health-infobase.canada.ca/src/data/wastewater/wastewater_aggregate.csv>
- `wastewater_trend.csv` — <https://health-infobase.canada.ca/src/data/wastewater/wastewater_trend.csv>

Those files, the raw snapshots this project keeps of them, and any values derived from them are
**excluded from the code licence**. The code licence grants you nothing in relation to them.

## 4. The terms that do apply to the data

The dashboard that publishes these files links to the
[Government of Canada Terms and Conditions](https://www.canada.ca/en/transparency/terms.html), which
permit non-commercial reproduction subject to three conditions:

> Unless otherwise specified you may reproduce the materials in whole or in part for non-commercial
> purposes, and in any format, without charge or further permission, provided you do the following:
>
> - exercise due diligence in ensuring the accuracy of the materials reproduced
> - indicate both the complete title of the materials reproduced, as well as the author (where available)
> - indicate that the reproduction is a copy of the version available at [URL where original document is available]

Commercial redistribution requires prior written permission from the copyright administrator and is
outside this project's scope.

The Open Government Licence – Canada v2.0 is **not** relied on here. It was not identified as
applying to these two files; the Open Government Portal record that carries it lists older
`covidLive` URLs instead. See `docs/licence-review.md`, rows 14–18.

## 5. What this project publishes

Published outputs are limited to two scopes:

- **(a) Counts.** How many records changed, appeared or disappeared between versions, by virus and
  location. No individual measured values.
- **(b) Changed values.** The before and after values of fields that changed between two versions.
  This includes the last weekly average of a row that disappeared, and the weekly averages on either
  side of a missing week.

**Raw data files are not redistributed.** Snapshots stay in a private store. PHAC has been asked
whether the raw files may be shared and has not yet answered that question. If that changes, this file
will be updated first.

Every published report carries an attribution block naming the complete title, the author, the
original URLs, and the exact captures used. That block is generated from the capture manifest, so it
cannot drift from the data it describes.

## 6. Your obligations if you reuse the data or the reports

Drainlog holds no right to grant you permission for PHAC material, and does not attempt to. This
repository's terms place an obligation on you rather than a licence:

> If you reuse PHAC data obtained through this project, or values reproduced from it in a report, you
> must satisfy the Government of Canada Terms and Conditions yourself. That means doing your own
> accuracy checks, naming the complete title and the Public Health Agency of Canada as author, and
> stating that your copy reproduces the version available at the original URL.

You also may not use the material in a way that suggests official status or endorsement by the
Public Health Agency of Canada or the Government of Canada, and you may not reproduce Government of
Canada symbols such as the Canada wordmark or the Arms of Canada.

## 7. Attribution

Title: **National Wastewater Monitoring of Pathogens (NWMP): Respiratory virus activity**
Author: **Public Health Agency of Canada**

Both were read from the live dashboard page metadata on 2026-12-27. See
`docs/licence-review.md`, rows 24–25.

## 8. Capture times

Each snapshot is recorded with its own UTC capture time and SHA-256 hash in the capture manifest, and
every published report prints the captures it used. A fixed list of timestamps does not belong in
this file, because captures accumulate and any list written here would be wrong within a day.

The point of the timestamps is that the page's own "last updated" dates are unreliable: on
2026-12-27 the dashboard showed three different dates in three places. Our capture time is the only
version identifier we can defend.

## 9. What we could not confirm

- Whether OGL-Canada v2.0 covers the two current CSV URLs. No designation or portal record was
  identified for them.
- Whether partner laboratories that contribute measurements place restrictions on reuse of the
  values they produce. No restriction is stated on the PHAC pages; none is excluded either.
- Whether redistribution of the raw CSV files is permitted. This is why section 5 excludes it.

These are open questions, not settled conclusions. `docs/licence-review.md` records what would
change each answer.

## 10. No warranty, no endorsement

The data is published by the Government of Canada "as is", and this project passes it on without
warranty of any kind. Drainlog is independent: it is not affiliated with, endorsed by, or produced by
the Public Health Agency of Canada or the Government of Canada. Differences this project reports are
**observed changes**, not confirmed corrections, unless a PHAC bulletin says otherwise.

## 11. Questions

Licence questions about the underlying data should go to the programme that publishes it:
`nmlwastewater@phac-aspc.gc.ca`.

Questions about this file or the code licence can be raised in the repository's issue tracker.
