# Backlog (out-of-scope ideas, one line each)

- French-language quality report (TBD): decide after prospect feedback (no one to verify translation yet).
- Rename to `wastewater-watchdog-ca` if prospects dislike `drainlog-ca`.
- Rename local folder `CWFRM` to match the repo name (optional).
- Add `DATA_LICENSE.md` before publishing data or reports; exclude PHAC snapshots/data from the code licence and record terms, attribution, source URL and capture timestamps.
- Email `nmlwastewater@phac-aspc.gc.ca` to ask whether current `/src/data/wastewater/` CSVs are covered by OGL-Canada v2.0 like the older COVID-19 wastewater files; treat this as non-blocking clarification.
- Confirm how third-party partner-laboratory rights apply to reuse of PHAC wastewater data.
- Investigate why GitHub Actions shows no scheduled attempts or runs for the fixed stopgap workflow.
- V1 dbt: refine the `gaps` model beyond single-week interior holes so multi-week missing interior periods are also caught (current design definition in 01-design.md covers only one missing week between two present weeks).
- Trend key research (potential, not scheduled): test whether `(Location, measureid, weekStart)` is unique in files that carry `weekStart`, whether duplicate rows are distinct groupings, and whether `min`/`max` and `t_low`/`t_high` are comparable; only then could trend get version models.
- Learning/portfolio docs: one living document per technology under `docs/` (started with `04-dbt-map.md`); each new one is proposed with a justification and approved by the owner before it is created, then extended as the project grows.
- dbt OSS 2.x (Rust, Apache 2.0): evaluate after V2 as an alternative to dbt-core 1.12.
- RustFS: re-evaluate as a SeaweedFS alternative once its S3 conditional-write behaviour is documented officially.
- Per-measure or per-site materiality rules (including a minimum absolute change) if prospects supply domain rules.
- Coverage-shift caveat between weeks ("this value covers less of the population than the week before"): consider only if prospects ask.
- Current-versus-historical level comparisons: not planned; this is virus-level interpretation, a stated non-goal.
- V2.5 if setup deferral is triggered: Grafana first, then SeaweedFS; neither component is permanently cut.
