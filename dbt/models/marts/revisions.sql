-- One row per key, version pair and field that actually changed.
--
-- A key appears here once per changed field: if `w_avg` and `max` both moved, that is two
-- rows. A key whose values are all equal is not a revision and does not appear at all.
--
-- Tiers decide what the report shows, not what is stored: every observed change is kept.
-- Rules (docs/design.md, "Comparison rules"):
--   relative difference = |new - old| / |old|, so 10 to 25 is 1.5 (150%)
--   noise = at or below `noise_threshold` (default 0.000001)
--   main  = `w_avg` above `main_threshold` (default 0.01), or a w_avg with no relative difference (a blank,
--           a non-number, or an old value of 0)
--   note  = everything else, including a difference of exactly 1%

{{ config(materialized='table') }}

with compared as (

    {{ compare_adjacent_versions(
        ref('stg_aggregate'),
        source('raw', 'captures'),
        source('raw', 'snapshots')
    ) }}

),

-- One row per compared key and field. VALUES ... LATERAL is PostgreSQL's way to unpivot
-- four wide columns into four rows without writing four UNION ALL branches.
changed_fields as (

    select
        c.pair_number,
        c.old_snapshot_id,
        c.new_snapshot_id,
        c.location,
        c.site,
        c.weekstart,
        c.measureid,
        f.field,
        f.old_value,
        f.new_value
    from compared c
    cross join lateral (
        values
            ('w_avg', c.old_w_avg, c.new_w_avg),
            ('min', c.old_min, c.new_min),
            ('max', c.old_max, c.new_max),
            ('populationcoverage', c.old_populationcoverage, c.new_populationcoverage)
    ) as f (field, old_value, new_value)
    where c.status = 'revised'
      -- `is distinct from` treats NULL as a comparable value; blanks are empty strings here.
      and f.old_value is distinct from f.new_value

),

with_difference as (

    select
        *,
        -- NULL when either side is not a number or the old value is 0: there is no relative
        -- difference to take.
        case
            when old_value ~ {{ number_pattern() }}
             and new_value ~ {{ number_pattern() }}
                then abs(new_value::numeric - old_value::numeric)
                     / nullif(abs(old_value::numeric), 0)
        end as relative_difference
    from changed_fields

)

select
    pair_number,
    old_snapshot_id,
    new_snapshot_id,
    location,
    site,
    weekstart,
    measureid,
    field,
    old_value,
    new_value,
    relative_difference,

    case
        -- Such a w_avg change cannot be measured; surface it rather than hide it.
        when relative_difference is null then
            case when field = 'w_avg' then 'main' else 'note' end
        when relative_difference <= {{ var('noise_threshold') }}::numeric then 'noise'
        when field = 'w_avg'
         and relative_difference > {{ var('main_threshold') }}::numeric then 'main'
        else 'note'
    end as tier

from with_difference
