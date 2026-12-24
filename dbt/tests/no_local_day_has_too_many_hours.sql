-- A local day has 23, 24 or 25 hours, depending on the operator's clock. More means a time zone error.
with days as (
    select ba_code, local_date, count(distinct period_utc) as hours
    from {{ ref('stg_eia__demand') }}
    where not is_region and series = 'demand'
    group by ba_code, local_date
)
select days.*
from days
inner join {{ ref('seed_balancing_authority') }} as ba on days.ba_code = ba.ba_code
where days.hours > timestampdiff(
    hour,
    to_utc_timestamp(cast(days.local_date as timestamp), ba.clock_zone),
    to_utc_timestamp(cast(date_add(days.local_date, 1) as timestamp), ba.clock_zone)
)
