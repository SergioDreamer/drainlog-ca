-- Missing keys that look like a hole inside a series rather than a series ending.
--
-- A key is a gap when its series (Location, site, measureid) is present in the NEWER version
-- exactly seven days before and exactly seven days after the missing week. Leading and
-- trailing removals are therefore not gaps: a retired site is not a hole.
--
-- This is deliberately narrow: it catches one missing week between two present weeks. A
-- multi-week hole is not caught yet (docs/backlog.md).

{{ config(materialized='table') }}

-- MATERIALIZED keeps the regex filter and the date cast in separate steps: the cast is only
-- evaluated on rows that already passed the filter, so a malformed weekstart cannot error.
with missing as materialized (

    select
        pair_number,
        old_snapshot_id,
        new_snapshot_id,
        location,
        site,
        measureid,
        weekstart,
        weekstart::date as weekstart_date
    from {{ ref('row_status') }}
    where status = 'missing'
      and weekstart ~ '^[0-9]{4}-[0-9]{2}-[0-9]{2}$'

),

newer_weeks as materialized (

    select
        snapshot_id,
        location,
        site,
        measureid,
        weekstart,
        weekstart::date as weekstart_date
    from {{ ref('stg_aggregate') }}
    where weekstart ~ '^[0-9]{4}-[0-9]{2}-[0-9]{2}$'

)

select
    m.pair_number,
    m.old_snapshot_id,
    m.new_snapshot_id,
    m.location,
    m.site,
    m.weekstart,
    m.measureid,
    before.weekstart as previous_weekstart,
    after.weekstart as next_weekstart
from missing m
join newer_weeks before
    on before.snapshot_id = m.new_snapshot_id
   and before.location = m.location
   and before.site = m.site
   and before.measureid = m.measureid
   and before.weekstart_date = m.weekstart_date - 7
join newer_weeks after
    on after.snapshot_id = m.new_snapshot_id
   and after.location = m.location
   and after.site = m.site
   and after.measureid = m.measureid
   and after.weekstart_date = m.weekstart_date + 7
