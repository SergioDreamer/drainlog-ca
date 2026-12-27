-- One row per (pair, key) in gaps: a missing week can only produce one gap record per pair.
-- Guards against join fan-out (for example when a reversion reuses the same new_snapshot_id).

select
    pair_number,
    location,
    site,
    weekstart,
    measureid,
    count(*) as duplicate_rows

from {{ ref('gaps') }}

group by pair_number, location, site, weekstart, measureid

having count(*) > 1
