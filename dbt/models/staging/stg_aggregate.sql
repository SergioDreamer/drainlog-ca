-- One row per site, week and measure, cleaned but not yet compared.
--
-- The raw rows are text exactly as published. Here they become:
--   * trimmed, keeping empty fields as empty strings (not NULL, so blank keys still join);
--   * numbers normalised so "11" and "11.0" are the same value;
--   * otherwise left as text, so an unexpected value is visible instead of silently lost.
--
-- Nothing in this model decides whether a value changed; that is the marts' job.

with source as (

    select * from {{ source('raw', 'aggregate_rows') }}

),

cleaned as (

    select
        snapshot_id,
        row_number,

        -- The confirmed key (docs/design.md, "Comparison rules").
        {{ trimmed_text('location') }} as location,
        {{ trimmed_text('site') }} as site,
        {{ trimmed_text('weekstart') }} as weekstart,
        {{ trimmed_text('measureid') }} as measureid,

        -- Context columns: kept for the report, never used to match rows.
        {{ trimmed_text('city') }} as city,
        {{ trimmed_text('province') }} as province,
        {{ trimmed_text('country') }} as country,
        {{ trimmed_text('epiyear') }} as epiyear,
        {{ trimmed_text('epiweek') }} as epiweek,
        {{ trimmed_text('pruid') }} as pruid,

        -- Compared fields.
        {{ normalised_number('w_avg') }} as w_avg,
        {{ normalised_number('min') }} as min,
        {{ normalised_number('max') }} as max,
        {{ normalised_number('populationcoverage') }} as populationcoverage

    from source

)

select * from cleaned
