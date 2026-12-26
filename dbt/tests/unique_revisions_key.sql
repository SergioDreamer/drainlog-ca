-- One row per (pair, key, field). A duplicate would mean the version join fanned out and
-- every count downstream would be inflated.

select
    pair_number,
    location,
    site,
    weekstart,
    measureid,
    field,
    count(*) as duplicate_rows

from {{ ref('revisions') }}

group by pair_number, location, site, weekstart, measureid, field

having count(*) > 1
