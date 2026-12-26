-- The counts in `versions` and the rows in `revisions` / `row_status` are computed by
-- separate models that share one macro. If they ever disagree, one of the models is wrong
-- and every report number downstream is suspect. This test returns a row per disagreement.

with counted as (

    select pair_number, revised_count, added_count, missing_count
    from {{ ref('versions') }}

),

revised as (

    select pair_number, count(*) as revised_keys
    from (
        select distinct pair_number, location, site, weekstart, measureid
        from {{ ref('revisions') }}
    ) distinct_keys
    group by pair_number

),

status as (

    select
        pair_number,
        count(*) filter (where status = 'added') as added_keys,
        count(*) filter (where status = 'missing') as missing_keys
    from {{ ref('row_status') }}
    group by pair_number

)

select
    counted.pair_number,
    counted.revised_count,
    coalesce(revised.revised_keys, 0) as detail_revised,
    counted.added_count,
    coalesce(status.added_keys, 0) as detail_added,
    counted.missing_count,
    coalesce(status.missing_keys, 0) as detail_missing

from counted
left join revised on revised.pair_number = counted.pair_number
left join status on status.pair_number = counted.pair_number

where counted.revised_count <> coalesce(revised.revised_keys, 0)
   or counted.added_count <> coalesce(status.added_keys, 0)
   or counted.missing_count <> coalesce(status.missing_keys, 0)
