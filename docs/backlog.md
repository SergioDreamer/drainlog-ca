# Backlog (out-of-scope ideas, one line each)

- French-language quality report (TBD): decide after prospect feedback (no one to verify translation yet).
- Rename to `wastewater-watchdog-ca` if prospects dislike `drainlog-ca`.
- Rename local folder `CWFRM` to match the repo name (optional).
- Await a substantive reply: the email sent 2026-12-27 was referred to PHAC's IP team on 2026-12-29 with an 8+ week turnaround, so not before 2027-02-23. Non-blocking: scopes (a) and (b) do not wait for it, but a reply decides scope (c).
- Confirm how third-party partner-laboratory rights apply to reuse of PHAC wastewater data.
- Match PHAC's technical-notes Bulletins table (official correction notices, e.g. the 2026-02-27 RSV quantification correction) against observed changes, so a change confirmed by PHAC can be labelled a correction instead of "cause unknown". Needs T2 first.
- Find out why GitHub starts the stopgap's scheduled runs hours late and drops some (44 of 73 slots ran, 2026-12-11 to 2026-12-29; see `docs/STATE.md`), or stop depending on one schedule (T7).
- Trend key research (potential, not scheduled): test whether `(Location, measureid, weekStart)` is unique in files that carry `weekStart`, whether duplicate rows are distinct groupings, and whether `min`/`max` and `t_low`/`t_high` are comparable; only then could trend get version models.
- Learning/portfolio guides: one living document per technology under `docs/guides/<tech>.md` (started with `docs/guides/dbt.md`, lowercase slug, no numeric prefix); each new one is proposed with a justification and approved by the owner before it is created, then extended as the project grows.
- dbt OSS 2.x (Rust, Apache 2.0): evaluate after V2 as an alternative to dbt-core 1.12.
- RustFS: re-evaluate as a SeaweedFS alternative once its S3 conditional-write behaviour is documented officially.
- Per-measure or per-site materiality rules (including a minimum absolute change) if prospects supply domain rules.
- Coverage-shift caveat between weeks ("this value covers less of the population than the week before"): consider only if prospects ask.
- Current-versus-historical level comparisons: not planned; this is virus-level interpretation, a stated non-goal.
- V2.5 if setup deferral is triggered: Grafana first, then SeaweedFS; neither component is permanently cut.
- Multi-architecture image (add linux/arm64): the CI image is linux/amd64 only; local Kubernetes on an Apple Silicon machine needs arm64 or a locally built image (V2).
- `drainlog trace` (proposed V1 task after T6): follow one key through raw rows, versions and revisions to the report line; public examples use a synthetic key.
