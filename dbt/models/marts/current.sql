-- The rows of the most recent version: what the published file says right now.
--
-- This reads the version list directly rather than `versions`, because `versions` holds
-- pairs and would be empty when only one version has ever been captured.

{{ config(materialized='table') }}

with versions as (

    {{ aggregate_versions(source('raw', 'captures'), source('raw', 'snapshots')) }}

),

latest as (

    select version_number, snapshot_id, captured_at
    from versions
    order by version_number desc
    limit 1

)

select
    l.version_number,
    l.snapshot_id,
    l.captured_at,

    a.row_number,
    a.location,
    a.site,
    a.weekstart,
    a.measureid,
    a.city,
    a.province,
    a.country,
    a.epiyear,
    a.epiweek,
    a.pruid,
    a.w_avg,
    a.min,
    a.max,
    a.populationcoverage

from latest l
join {{ ref('stg_aggregate') }} a on a.snapshot_id = l.snapshot_id
