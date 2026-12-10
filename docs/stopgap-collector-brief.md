# Brief: throwaway stopgap collector

**Status: throwaway.** Owner exception to the normal gate order, approved 2026-12-10 (see [STATE.md](STATE.md)). This is not the project design and must not be used as a base for the real design, plan or code. Time cap: about 1 hour. If it grows past that, stop and report.

## Why
PHAC keeps no archive of earlier versions of its files. Every week we don't save a copy is lost. We need raw snapshots and the response headers early, to learn (a) whether PHAC revises published values and (b) when it actually publishes.

## Where
A new, separate **private** repo `drainlog-ca-raw` (owner creates it empty at https://github.com/SergioDreamer/drainlog-ca-raw). Create the local folder next to the main project, `git init -b main`, add that remote, commit, and tell the owner when to push. Do not push. Do not touch the `drainlog-ca` repo except to report back.

## What to build (keep it small)
1. One Python script (standard library only) that downloads, one after the other:
   - https://health-infobase.canada.ca/src/data/wastewater/wastewater_aggregate.csv
   - https://health-infobase.canada.ca/src/data/wastewater/wastewater_trend.csv
   Plain GET (not conditional), a User-Agent that names the project and links to https://github.com/SergioDreamer/drainlog-ca, a timeout and at most 2 retries. Do not add other files without asking the owner.
2. For each download, compute the SHA-256 of the exact bytes. Save the bytes unchanged as `objects/<sha256>.csv` only if that hash isn't already saved.
3. Append one JSON line per file per run to `log/fetch-log.jsonl`: UTC time, URL, HTTP status, sha256, byte size, `new_content` true/false, and the response headers (all of them; we don't yet know which are useful, e.g. ETag, Last-Modified).
4. If a response is not 200, empty, or doesn't look like CSV (no comma in the first line), don't save it as an object, log it as rejected, and make the run fail visibly.
5. A GitHub Actions workflow: `cron` every 6 hours at an odd minute (e.g. `17 */6 * * *`), plus manual trigger. Standard Linux runner only. Pin action versions (verify the version; don't guess). `permissions: contents: write` only. Commit and push the new objects and the log using `GITHUB_TOKEN`. Because the log changes every run, each run also acts as a heartbeat for the repo. Use a `concurrency` group so two runs can't overlap.
6. README that says in the first line: "Throwaway stopgap collector for drainlog-ca. Not the project design." Explain in a few lines how it works and how to run it.

## Not in scope
Docker, Dagster, dbt, Kubernetes, cloud, analysis, reports, publishing anything, parsing the CSV content, extra files, secrets or personal tokens.

## Seed
The owner downloaded these files from PHAC into `data/raw/` of the main project. The filenames say `_20261203`, but the owner states the real download was **2026-12-07**: aggregate at 10:18, the others 3-10 minutes later (file modification times agree: aggregate 10:18, trend 10:26). Time zone not confirmed; log it as "owner local time, zone unconfirmed". Ask the owner for the file paths if you can't read them. Add only `wastewater_aggregate` and `wastewater_trend` as objects and log lines marked `"seed": true` with these dates. Do not copy the other files.

## Acceptance and verification
- Run the script twice locally; the second run saves no new object and logs `new_content: false`. Show the commands and output.
- Simulate a changed file (for example with a small local HTTP server) and show that a new object appears.
- One real run against PHAC succeeded: both hashes recorded, headers present in the log.
- The workflow file passes a syntax check (e.g. `actionlint`, if installable); say honestly if the scheduled run has not yet been observed.
- No secrets in the repo. `git status` clean.

## Report back
What changed, what was verified (commands and results), what is unverified (for example: whether the schedule ran, whether workflow commits keep the schedule from being disabled after 60 days of inactivity).
