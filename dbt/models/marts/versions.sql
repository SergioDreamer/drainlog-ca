-- One row per pair of neighbouring versions, with what changed between them.
--
-- A "version" is one distinct published content, not one download: if the same file is
-- captured five times, it is one version. The comparison rules live in
-- macros/versioning.sql so that every mart uses the same definition.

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
    old_captured_at,
    new_snapshot_id,
    new_captured_at,

    -- Counted per version pair (decision D2 in docs/03-v1-plan.md): unchanged rows are
    -- counted, never stored one by one.
    count(*) filter (where status = 'added') as added_count,
    count(*) filter (where status = 'missing') as missing_count,
    count(*) filter (where status = 'revised') as revised_count,
    count(*) filter (where status = 'unchanged') as unchanged_count

from compared

group by pair_number, old_snapshot_id, old_captured_at, new_snapshot_id, new_captured_at
order by pair_number
