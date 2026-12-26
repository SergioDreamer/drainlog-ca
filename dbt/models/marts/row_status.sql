-- Keys that appeared or disappeared between two neighbouring versions.
--
-- Only `added` and `missing` are stored: `revised` lives in `revisions` (field level) and
-- `unchanged` is only counted, per decision D2 in docs/03-v1-plan.md.
--
-- No cause is assigned. A key can disappear because a site was retired, because a week was
-- withdrawn, or because the publisher re-cut the file; this model says only that the key is
-- absent from the newer version.

{{ config(materialized='table') }}

with compared as (

    {{ compare_adjacent_versions(
        ref('stg_aggregate'),
        source('raw', 'captures'),
        source('raw', 'snapshots')
    ) }}

)

select
    pair_number,
    old_snapshot_id,
    new_snapshot_id,
    location,
    site,
    weekstart,
    measureid,
    status
from compared
where status in ('added', 'missing')
