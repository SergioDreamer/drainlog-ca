-- Every loaded aggregate row, with when its file was first and last seen.
--
-- `first_captured_at` and `last_captured_at` are properties of the file content, not of the
-- row: identical content captured again does not create a second history entry, it only
-- moves `last_captured_at`. `capture_count` shows how often we happened to see it, which is
-- evidence of how often we looked, not of how often PHAC published.

{{ config(materialized='table') }}

with capture_span as (

    select
        c.snapshot_id,
        min(c.captured_at) as first_captured_at,
        max(c.captured_at) as last_captured_at,
        count(*) as capture_count
    from {{ source('raw', 'captures') }} c
    join {{ source('raw', 'snapshots') }} s on s.id = c.snapshot_id
    where s.dataset = 'wastewater_aggregate'
      and s.status = 'loaded'
    group by c.snapshot_id

)

select
    h.snapshot_id,
    h.row_number,

    c.first_captured_at,
    c.last_captured_at,
    c.capture_count,

    h.location,
    h.site,
    h.weekstart,
    h.measureid,
    h.city,
    h.province,
    h.country,
    h.epiyear,
    h.epiweek,
    h.pruid,
    h.w_avg,
    h.min,
    h.max,
    h.populationcoverage

from {{ ref('stg_aggregate') }} h
join capture_span c on c.snapshot_id = h.snapshot_id
