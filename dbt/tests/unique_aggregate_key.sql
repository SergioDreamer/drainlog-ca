-- The aggregate key is (Location, site, weekstart, measureid), unique within one
-- published file (docs/design.md, "Comparison rules"). dbt's built-in `unique` test works on a
-- single column, so this singular test checks the combination instead: it returns a row
-- for every key that appears more than once in the same snapshot, and any returned row
-- makes `dbt build` fail.

select
    snapshot_id,
    location,
    site,
    weekstart,
    measureid,
    count(*) as duplicate_rows

from {{ ref('stg_aggregate') }}

group by snapshot_id, location, site, weekstart, measureid

having count(*) > 1
