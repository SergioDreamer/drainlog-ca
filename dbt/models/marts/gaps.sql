-- Missing keys that are holes inside a series rather than the end of one.
--
-- A missing key is a gap when the NEWER version still has rows for the same series
-- (Location, site, measureid) both before and after the missing week. A series that simply
-- starts later or ends earlier therefore produces no gaps: only interior holes count.
--
-- `gap_kind` separates a clean single-week hole (both neighbours exactly seven days away)
-- from a wider hole, where the series skips several weeks. `days_before` and `days_after`
-- say how far the nearest present weeks are, so a three-week hole is visible as such.
--
-- Weeks are compared as dates, not as EpiWeek numbers: EpiWeek restarts at 1 every year, so
-- "the previous week" arithmetic would need year-rollover logic, while weekstart is the date
-- the series is actually indexed by. Every real weekstart is a valid YYYY-MM-DD (checked on
-- all 753,976 loaded rows), and the regex keeps a malformed value from reaching the cast.

{{ config(materialized='table') }}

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

present as materialized (

    select
        snapshot_id,
        location,
        site,
        measureid,
        weekstart::date as weekstart_date
    from {{ ref('stg_aggregate') }}
    where weekstart ~ '^[0-9]{4}-[0-9]{2}-[0-9]{2}$'

),

-- One list per series and snapshot: the weeks that are present, plus the weeks that are
-- missing from that same snapshot.
series as (

    select snapshot_id, location, site, measureid, weekstart_date, true as is_present
    from present

    union all

    -- DISTINCT prevents fan-out if a reversion makes the same snapshot `new_snapshot_id`
    -- in more than one pair with the same missing week.
    select distinct new_snapshot_id, location, site, measureid, weekstart_date, false as is_present
    from missing

),

with_neighbours as (

    select
        snapshot_id,
        location,
        site,
        measureid,
        weekstart_date,
        is_present,

        -- Nearest present week before and after, ignoring missing rows in between. FILTER
        -- keeps the window frame from picking up a neighbouring missing week as a neighbour.
        max(weekstart_date) filter (where is_present) over (
            partition by snapshot_id, location, site, measureid
            order by weekstart_date
            rows between unbounded preceding and 1 preceding
        ) as previous_present_date,

        min(weekstart_date) filter (where is_present) over (
            partition by snapshot_id, location, site, measureid
            order by weekstart_date
            rows between 1 following and unbounded following
        ) as next_present_date

    from series

)

select
    m.pair_number,
    m.old_snapshot_id,
    m.new_snapshot_id,
    m.location,
    m.site,
    m.weekstart,
    m.measureid,

    n.previous_present_date as previous_weekstart,
    n.next_present_date as next_weekstart,
    n.weekstart_date - n.previous_present_date as days_before,
    n.next_present_date - n.weekstart_date as days_after,

    case
        when n.weekstart_date - n.previous_present_date = 7
         and n.next_present_date - n.weekstart_date = 7 then 'single_week'
        else 'multi_week'
    end as gap_kind

from with_neighbours n
join missing m
    on m.new_snapshot_id = n.snapshot_id
    and m.location = n.location
    and m.site = n.site
    and m.measureid = n.measureid
    and m.weekstart_date = n.weekstart_date
where not n.is_present
  and n.previous_present_date is not null
  and n.next_present_date is not null
