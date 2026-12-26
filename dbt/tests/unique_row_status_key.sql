-- One row per (pair, key): a key is either added or missing in a given pair, never both,
-- and never twice.

select
    pair_number,
    location,
    site,
    weekstart,
    measureid,
    count(*) as duplicate_rows

from {{ ref('row_status') }}

group by pair_number, location, site, weekstart, measureid

having count(*) > 1
