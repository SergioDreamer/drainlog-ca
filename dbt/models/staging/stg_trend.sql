-- Current-snapshot trend rows, trimmed and given stable column names.
--
-- The loader already mapped the two historical interval variants (min/max and
-- t_low/t_high) to interval_lower/interval_upper, and stored weekStart as NULL in the
-- older files that lack it. Whether the two variants mean the same thing is NOT
-- established, so this model deliberately stops at cleaning: no key is proven, no
-- version comparison, no changed/missing/added rows. It exists for schema-drift checks.

with source as (

    select * from {{ source('raw', 'trend_rows') }}

),

cleaned as (

    select
        snapshot_id,
        row_number,

        {{ trimmed_text('location') }} as location,
        {{ trimmed_text('measureid') }} as measureid,
        {{ trimmed_text('latesttrend') }} as latest_trend,
        {{ trimmed_text('pruid') }} as pruid,
        {{ trimmed_text('interval_lower') }} as interval_lower,
        {{ trimmed_text('interval_upper') }} as interval_upper,
        {{ trimmed_text('latestlevel') }} as latest_level,
        {{ trimmed_text('grouping') }} as grouping,
        {{ trimmed_text('city') }} as city,
        {{ trimmed_text('province') }} as province,
        {{ trimmed_text('country') }} as country,
        {{ trimmed_text('viral_activity_level') }} as viral_activity_level,
        {{ trimmed_text('weekstart') }} as weekstart

    from source

)

select * from cleaned
