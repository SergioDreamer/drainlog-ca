# Backlog (out-of-scope ideas, one line each)

- French-language quality report (TBD): decide after prospect feedback (no one to verify translation yet).
- Rename to `wastewater-watchdog-ca` if prospects dislike `drainlog-ca`.
- Rename local folder `CWFRM` to match the repo name (optional).
- Add a root `LICENSE` with the code licence and connect it to `DATA_LICENSE.md` in both directions; `DATA_LICENSE.md` currently refers to "the repository's code licence (to be added in `LICENSE`)", and until it exists all rights are reserved by default.
- Await a reply to the email sent to `nmlwastewater@phac-aspc.gc.ca` on 2026-12-27 (OGL coverage of the current `/src/data/wastewater/` CSVs, partner-laboratory restrictions, whether the raw files may be redistributed); none as of 2026-12-28. Non-blocking: scopes (a) and (b) do not wait for it, but a reply decides scope (c).
- Confirm how third-party partner-laboratory rights apply to reuse of PHAC wastewater data.
- Match PHAC's technical-notes Bulletins table (official correction notices, e.g. the 2026-02-27 RSV quantification correction) against observed changes, so a change confirmed by PHAC can be labelled a correction instead of "cause unknown". Needs T2 first.
- Investigate why GitHub Actions shows no scheduled attempts or runs for the fixed stopgap workflow.
- Trend key research (potential, not scheduled): test whether `(Location, measureid, weekStart)` is unique in files that carry `weekStart`, whether duplicate rows are distinct groupings, and whether `min`/`max` and `t_low`/`t_high` are comparable; only then could trend get version models.
- Learning/portfolio guides: one living document per technology under `docs/guides/<tech>.md` (started with `docs/guides/dbt.md`, lowercase slug, no numeric prefix); each new one is proposed with a justification and approved by the owner before it is created, then extended as the project grows.
- dbt OSS 2.x (Rust, Apache 2.0): evaluate after V2 as an alternative to dbt-core 1.12.
- RustFS: re-evaluate as a SeaweedFS alternative once its S3 conditional-write behaviour is documented officially.
- Per-measure or per-site materiality rules (including a minimum absolute change) if prospects supply domain rules.
- Coverage-shift caveat between weeks ("this value covers less of the population than the week before"): consider only if prospects ask.
- Current-versus-historical level comparisons: not planned; this is virus-level interpretation, a stated non-goal.
- V2.5 if setup deferral is triggered: Grafana first, then SeaweedFS; neither component is permanently cut.
