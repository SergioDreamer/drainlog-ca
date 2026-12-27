# G1 licence review — PHAC wastewater data

Input to the **G1** publication gate. This is research, not legal advice. Every claim below is tied to
an official Government of Canada page, the wording is quoted, and the date checked is recorded. Where
the sources are silent, this document says so instead of filling the gap.

Longer than two pages on purpose: it is the evidence record the G1 decision rests on, and the plan
(`docs/03-v1-plan.md`, T5) requires a claim-by-claim table.

**Date checked: 2026-12-27.** Sources change; re-check before relying on this after that date.

## 1. How to read the status column

| Status | Meaning |
|---|---|
| **Verified** | The quoted wording was read directly on the official page on the date checked. |
| **Not identified** | The pages and records listed in section 3 were searched, and no such statement or record was found. This is a finding about the search, not proof that the thing does not exist. |
| **Interpretation** | The quoted wording is verified, but applying it to our specific files is our reading, not the source's own words. |

"Not identified" is used deliberately in place of "unverified": the research was done, so describing
the result as merely unverified would understate it. The separate consequence line in each row keeps
the legal question honest.

## 2. Evidence table

| # | Claim | Official link | Quoted wording | Status |
|---|---|---|---|---|
| 1 | Canada.ca permits non-commercial reproduction without further permission, subject to three conditions | [Canada.ca Terms and conditions](https://www.canada.ca/en/transparency/terms.html) | "Unless otherwise specified you may reproduce the materials in whole or in part for non-commercial purposes, and in any format, without charge or further permission, provided you do the following: exercise due diligence in ensuring the accuracy of the materials reproduced; indicate both the complete title of the materials reproduced, as well as the author (where available); indicate that the reproduction is a copy of the version available at [URL where original document is available]" | **Verified** |
| 2 | That permission is conditional on nothing else being specified for the material | Same page | "Unless otherwise specified" (opening the non-commercial reproduction paragraph) | **Verified** |
| 3 | Commercial redistribution needs prior written permission | Same page | "Unless otherwise specified, you may not reproduce materials on this site, in whole or in part, for the purposes of commercial redistribution without prior written permission from the copyright administrator." | **Verified** |
| 4 | Some Canada.ca content may be owned by a third party, and copyright ownership is indicated per page | Same page | "Some of the content on this site may be subject to the copyright of another party. Where information has been produced or copyright is not held by the Government of Canada, the materials are protected under the Copyright Act, and international agreements. Details concerning copyright ownership are indicated on the relevant page(s)." | **Verified** |
| 5 | Government of Canada symbols may not be reproduced | Same page | "The official symbols of the Government of Canada, including the Canada wordmark, the Arms of Canada, and the flag symbol may not be reproduced, whether for commercial or non-commercial purposes, without prior written authorization." | **Verified** |
| 6 | The Canada.ca terms govern the wastewater dashboard, because the dashboard links to them in its footer | [NWMP dashboard](https://health-infobase.canada.ca/wastewater/) | Footer link text "Terms and conditions" pointing to `https://www.canada.ca/en/transparency/terms.html` | **Verified** |
| 7 | Applying row 1 to the two CSV downloads is our reading, not a statement on the page | Same page | The page links the CSVs as "Download viral load data (.csv)" and "Download viral load trend data (.csv)" with no separate licence text | **Interpretation** |
| 8 | OGL-Canada v2.0 grants a broad licence, including commercial use, with attribution | [Open Government Licence – Canada](https://open.canada.ca/en/open-government-licence-canada) | "The Information Provider grants you a worldwide, royalty-free, perpetual, non-exclusive licence to use the Information, including for commercial purposes, subject to the terms below." | **Verified** |
| 9 | OGL applies only to information *offered under it* | Same page | "'Information' means information resources protected by copyright or other information that is offered for use under the terms of this licence." | **Verified** |
| 10 | OGL requires attribution, or a standard statement if none is given | Same page | "Acknowledge the source of the Information by including any attribution statement specified by the Information Provider(s) and, where possible, provide a link to this licence." / "Contains information licensed under the Open Government Licence – Canada." | **Verified** |
| 11 | OGL excludes third-party rights | Same page | "This licence does not grant you any right to use: Personal Information; third party rights the Information Provider is not authorized to license; the names, crests, logos, or other official symbols of the Information Provider; and Information subject to other intellectual property rights, including patents, trade-marks and official marks." | **Verified** |
| 12 | OGL does not imply endorsement | Same page | "This licence does not grant you any right to use the Information in a way that suggests any official status or that the Information Provider endorses you or your use of the Information." | **Verified** |
| 13 | OGL is versioned and dated | Same page | "This is version 2.0 of the Open Government Licence – Canada." Date modified: 2022-12-02 | **Verified** |
| 14 | No OGL designation is identified for the two current CSV URLs | Dashboard, `about.html`, `technical-notes.html`, data dictionary CSV, Open Government Portal searches (section 3) | No OGL statement, licence badge or portal resource record naming `wastewater_aggregate.csv` or `wastewater_trend.csv` | **Not identified** — consequence: whether OGL applies without an explicit designation is unresolved, and Drainlog does not rely on it |
| 15 | The only PHAC wastewater dataset on the Open Government Portal is an older record, and it is under OGL | [COVID-19 Wastewater](https://open.canada.ca/data/en/dataset/557423f9-8d0e-4904-8b5e-3d5ebe2a842e) | Title "COVID-19 Wastewater"; Publisher "Public Health Agency of Canada"; "Licence: Open Government Licence - Canada"; resources list `https://health-infobase.canada.ca/src/data/covidLive/wastewater/covid19-wastewater.csv` and `.../covid19-wastewater-trend.csv` | **Verified** |
| 16 | That portal record was last modified in 2022 and has not been updated to the current URLs | Same page | "Record Released: 2022-08-03"; "Record Modified: 2022-08-03"; "Date Published: 2022-04-29" | **Verified** |
| 17 | The live dashboard's own dates disagree with each other | [NWMP dashboard](https://health-infobase.canada.ca/wastewater/) | Visible "Last updated: 2024-11-12"; body text "This report was last updated on August 19, 2026 with data up to and including August 16, 2026."; page metadata `dcterms.modified` = 2025-06-06 | **Verified** — consequence: attribution must carry our own capture time, not the page's date |
| 18 | The live dashboard still serves its data dictionary from the older `covidLive` path | Same page | "Download the data dictionary (.csv)" links to `https://health-infobase.canada.ca/src/data/covidLive/wastewater/covid19-wastewater-data-dictionary-en.csv` | **Verified** — consequence: the page mixes old and new paths, so the portal record cannot be assumed to describe the current files |
| 19 | Data comes from the National Microbiology Laboratory and partner laboratories | [NWMP dashboard](https://health-infobase.canada.ca/wastewater/) | "This information is based on wastewater samples submitted for testing to the National Microbiology Laboratory or a participating partner laboratory." | **Verified** |
| 20 | Partner laboratories test a substantial share of sites | Same page | "The National Microbiology Laboratory conducts testing for over 30 sites across Canada, with partner laboratories conducting testing for other sites." | **Verified** |
| 21 | Publication of site results is decided by provinces, territories and municipalities | Same page | "Site selection and the decision to publish results on the dashboard is always at the discretion of provinces, territories and municipalities." | **Verified** |
| 22 | Named partner organisations | [About the dashboard](https://health-infobase.canada.ca/wastewater/about.html) | "Our partners include municipal, provincial and territorial governments, as well as other federal departments and academia." Named: Canadian Wastewater Survey (with Statistics Canada), City of Winnipeg, VitalitéNB, Government of Newfoundland and Labrador, Government of Prince Edward Island, City of Regina / Saskatchewan Health Authority / EPCOR Water Prairies, City of Whitehorse / Government of Yukon / One Yukon Coalition | **Verified** |
| 23 | No partner-laboratory copyright restriction is stated on the PHAC pages | Dashboard, `about.html`, `technical-notes.html` | No third-party copyright notice appears on these pages | **Not identified** — consequence: the carve-out in rows 4 and 11 cannot be ruled out for partner-derived values |
| 24 | Exact dataset title for attribution | [NWMP dashboard](https://health-infobase.canada.ca/wastewater/) | Page heading "National Wastewater Monitoring of Pathogens (NWMP): Respiratory virus activity"; HTML `<title>` and `dcterms.title` "National Wastewater Monitoring of Pathogens (NWMP) – Canada.ca" | **Verified** |
| 25 | Exact author for attribution | Same page | `<meta name="author" content="Public Health Agency of Canada">`; `<meta name="dcterms.creator" content="Public Health Agency of Canada">` | **Verified** |
| 26 | The programme contact address | [Wastewater monitoring](https://www.canada.ca/en/public-health/services/emergency-preparedness-response/wastewater-monitoring.html) | "For any inquiries, please contact nmlwastewater@phac-aspc.gc.ca." | **Verified** |

## 3. What was searched for the "not identified" rows

Run on 2026-12-27:

- `https://health-infobase.canada.ca/wastewater/` — page body, footer, `<meta>` tags, all `.csv` links.
- `https://health-infobase.canada.ca/wastewater/about.html` — partner list, acknowledgements.
- `https://health-infobase.canada.ca/wastewater/technical-notes.html` — methodology, limitations, bulletins.
- `https://health-infobase.canada.ca/src/data/covidLive/wastewater/covid19-wastewater-data-dictionary-en.csv`.
- Open Government Portal CKAN `package_search` for `wastewater organization:phac-aspc` — 2 records returned: the "COVID-19 Wastewater" dataset above and the general "Health Infobase" record. Neither lists the current CSV URLs.
- Open Government Portal CKAN `package_search` for `"National Wastewater Monitoring of Pathogens"` — 0 records.
- Open Government Portal CKAN `resource_search` for `url:wastewater_aggregate.csv` — 0 resources.
- Open Government Portal CKAN `resource_search` for `url:wastewater_trend.csv` — 0 resources.

## 4. Publication scope

Three scopes were assessed. The G1 decision covers what may be published, not what may be computed:
local and private processing is already permitted under the existing project rules.

| Scope | What it publishes | Assessment | Recommendation |
|---|---|---|---|
| **(a) Counts only** | Numbers of observed changes, additions and disappearances, by virus and location. No individual values. | Lowest exposure. These are facts about the data rather than a reproduction of it, and they carry no partner-derived measurements. Still attributed, because the counts derive from PHAC material. | **In scope** |
| **(b) Selected old and new values** | The largest observed changes with their before and after values, as the T2 report specifies. | Covered by "reproduce the materials in whole or in part ... in any format" (row 1); "in part" is the operative phrase. Requires the full attribution block, capture timestamps and no implication of endorsement (rows 1, 5, 12). | **In scope** |
| **(c) Raw files** | Redistribution of `wastewater_aggregate.csv` and `wastewater_trend.csv` themselves. | Highest exposure. It is whole-file reproduction rather than "in part"; the third-party carve-outs in rows 4 and 11 bite hardest on bulk redistribution of partner-derived values; and it duplicates PHAC's own distribution without adding public value. "Unless otherwise specified" (row 2) has not been tested against a dataset-specific restriction. | **Held** — put to PHAC in the email (Appendix A, question 3) |

(a) and (b) are not alternatives: the T2 report contains count sections and a largest-changes
section, so both are needed for the report to be built as designed.

## 5. Licence basis for `DATA_LICENSE.md`

1. **Primary basis:** the Canada.ca Terms and Conditions (rows 1–3), for non-commercial reproduction
   only, with the three conditions met in every published output.
2. **Not relied on:** OGL-Canada v2.0. It is not identified as applying to these two URLs (row 14),
   and it would in any case permit commercial use that this project does not claim.
3. **Residual risk:** third-party rights held by partner laboratories (rows 4, 11, 19–23). No
   restriction is stated, but none is excluded either. This is the reason scope (c) is held.
4. **No sublicensing.** Drainlog holds no right to grant PHAC material onward. `DATA_LICENSE.md`
   therefore places a pass-through obligation on reusers rather than pretending to license the data.
5. **Commercial use** of PHAC material is out of scope and would need written permission from the
   copyright administrator (row 3).

## 6. Attribution wording for the T2 report

Every published report must carry a block equivalent to this. Values in braces are filled from the
capture manifest at generation time, never typed by hand:

```text
Source and attribution
Data source: National Wastewater Monitoring of Pathogens (NWMP): Respiratory virus activity
Author: Public Health Agency of Canada
Original files: wastewater_aggregate.csv and wastewater_trend.csv
  https://health-infobase.canada.ca/src/data/wastewater/wastewater_aggregate.csv
  https://health-infobase.canada.ca/src/data/wastewater/wastewater_trend.csv
This report reproduces material from the version available at those URLs.
Captures used: {dataset} {captured_at UTC} SHA-256 {hash prefix}
Reproduced for non-commercial purposes under the Government of Canada Terms and
Conditions (https://www.canada.ca/en/transparency/terms.html). The Open Government
Licence - Canada v2.0 is not identified as applying to these two files.
Drainlog is independent. It is not affiliated with, endorsed by, or produced by the
Public Health Agency of Canada or the Government of Canada.
```

Rows 24 and 25 supply the title and author. Row 17 is why the capture time is ours and not the
page's "last updated" date. Row 5 and row 12 are why the independence sentence is there.

## 7. What would change this conclusion

- PHAC states that OGL-Canada v2.0 covers the current CSV URLs, or a portal record appears listing them.
- PHAC states a dataset-specific restriction, which would override row 1 under "unless otherwise specified".
- PHAC confirms or denies partner-laboratory restrictions, which decides scope (c).
- The Canada.ca terms page changes.

## Appendix A — email draft (owner sends; non-blocking)

Send to `nmlwastewater@phac-aspc.gc.ca`. One email, three numbered questions, no attachments. The
Canada.ca Content Style Guide treats plain language as a requirement of the Directive on the
Management of Communications, so the draft is short and direct on purpose.

```text
Subject: Licence question about the NWMP wastewater CSV files

Hello,

I maintain drainlog-ca, an independent, non-commercial open-source project that archives
the National Wastewater Monitoring of Pathogens CSV files and publishes a data-quality
report about observed changes between versions.

I would like to confirm the terms that apply to two files:
https://health-infobase.canada.ca/src/data/wastewater/wastewater_aggregate.csv
https://health-infobase.canada.ca/src/data/wastewater/wastewater_trend.csv

1. Does the Open Government Licence - Canada v2.0 apply to these two files? The Open
   Government Portal record I found (COVID-19 Wastewater, 557423f9-8d0e-4904-8b5e-
   3d5ebe2a842e) lists only the older /src/data/covidLive/wastewater/ files.

2. Do any partner laboratories place restrictions on reusing the values they contribute?

3. May we redistribute the CSV files themselves, or should we limit publication to
   derived summaries?

If this is not the right team, could you point me to who owns the data files?

Thank you for your time.

Serhii Zamrii
https://github.com/SergioDreamer/drainlog-ca
```

Do not send until the owner has read it. A reply is useful but not required for scopes (a) and (b).

## Appendix B — open items

- No root `LICENSE` exists yet, so `DATA_LICENSE.md` refers to "the repository's code licence (to be
  added in `LICENSE`)". Tracked in `docs/backlog.md`.
- Scope (c) stays held until PHAC replies or the owner decides otherwise.
- This review covers the aggregate and trend CSVs only. The Rt modelling CSV (V3) and the COVID
  variants CSV (out of scope) are not assessed here.
