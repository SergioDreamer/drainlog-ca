{#
  Versioning rules (docs/design.md, "Comparison rules") live here so that `versions`, `current`,
  `history`, `revisions`, `row_status` and `gaps` cannot drift apart.

  A version is a loaded aggregate snapshot at one point in capture order:
    * order captures by (captured_at, snapshot_id) so the order is deterministic;
    * consecutive captures of the same content collapse into one version;
    * a reversion (A, B, A) is a NEW version, because the content changed back.

  Relations are passed in as arguments rather than looked up with ref()/source() inside
  the macro, so the dependency graph is visible in each model that calls it.
#}


{% macro aggregate_versions(captures_relation, snapshots_relation) -%}

    with captures as (

        select
            c.snapshot_id,
            c.captured_at,
            row_number() over (order by c.captured_at, c.snapshot_id) as capture_rank
        from {{ captures_relation }} as c
        join {{ snapshots_relation }} as s on s.id = c.snapshot_id
        where s.dataset = 'wastewater_aggregate'
          and s.status = 'loaded'

    ),

    ordered as (

        select
            snapshot_id,
            captured_at,
            capture_rank,
            lag(snapshot_id) over (order by capture_rank) as previous_snapshot_id
        from captures

    ),

    version_starts as (

        select snapshot_id, captured_at, capture_rank
        from ordered
        -- `is distinct from` also handles the first row, whose lag is NULL.
        where previous_snapshot_id is distinct from snapshot_id

    )

    select
        snapshot_id,
        captured_at,
        row_number() over (order by capture_rank) as version_number
    from version_starts

{%- endmacro %}


{#
  One row per key in each neighbouring version pair, with the old and new values and a
  status of 'added', 'missing', 'revised' or 'unchanged'. This is the single definition
  of "what changed between two versions"; the marts only filter and aggregate it.
#}
{% macro compare_adjacent_versions(aggregate_relation, captures_relation, snapshots_relation) -%}

    with versions as (

        {{ aggregate_versions(captures_relation, snapshots_relation) }}

    ),

    pairs as (

        select
            o.version_number as pair_number,
            o.snapshot_id as old_snapshot_id,
            o.captured_at as old_captured_at,
            n.snapshot_id as new_snapshot_id,
            n.captured_at as new_captured_at
        from versions o
        join versions n on n.version_number = o.version_number + 1

    ),

    -- Keys that exist in the older version: they are unchanged, revised or missing.
    kept as (

        select
            p.pair_number,
            p.old_snapshot_id,
            p.old_captured_at,
            p.new_snapshot_id,
            p.new_captured_at,

            o.location,
            o.site,
            o.weekstart,
            o.measureid,

            o.w_avg as old_w_avg,
            n.w_avg as new_w_avg,
            o.min as old_min,
            n.min as new_min,
            o.max as old_max,
            n.max as new_max,
            o.populationcoverage as old_populationcoverage,
            n.populationcoverage as new_populationcoverage,

            case
                when n.snapshot_id is null then 'missing'
                when (o.w_avg, o.min, o.max, o.populationcoverage)
                    is distinct from
                    (n.w_avg, n.min, n.max, n.populationcoverage) then 'revised'
                else 'unchanged'
            end as status

        from pairs p
        join {{ aggregate_relation }} o
            on o.snapshot_id = p.old_snapshot_id
        left join {{ aggregate_relation }} n
            on n.snapshot_id = p.new_snapshot_id
            and n.location = o.location
            and n.site = o.site
            and n.weekstart = o.weekstart
            and n.measureid = o.measureid

    ),

    -- Keys that exist only in the newer version. A LEFT JOIN anti-join is used instead of
    -- NOT EXISTS so PostgreSQL can hash the two snapshots together.
    added as (

        select
            p.pair_number,
            p.old_snapshot_id,
            p.old_captured_at,
            p.new_snapshot_id,
            p.new_captured_at,

            n.location,
            n.site,
            n.weekstart,
            n.measureid,

            null::text as old_w_avg,
            n.w_avg as new_w_avg,
            null::text as old_min,
            n.min as new_min,
            null::text as old_max,
            n.max as new_max,
            null::text as old_populationcoverage,
            n.populationcoverage as new_populationcoverage,

            'added' as status

        from pairs p
        join {{ aggregate_relation }} n
            on n.snapshot_id = p.new_snapshot_id
        left join {{ aggregate_relation }} o
            on o.snapshot_id = p.old_snapshot_id
            and o.location = n.location
            and o.site = n.site
            and o.weekstart = n.weekstart
            and o.measureid = n.measureid
        where o.snapshot_id is null

    )

    select * from kept
    union all
    select * from added

{%- endmacro %}
