-- Finding 4: the US total misses by less than India, but single large US operators do not.
-- Run with: dbt show --target prod --select finding_4_india_and_us
with india as (

    select local_date, energy_error_share
    from {{ ref('agg_country_daily') }}
    where country_code = 'IN' and is_complete and local_date <= date '2026-11-13'

),

us as (

    select local_date, corrected_error_share as energy_error_share
    from {{ ref('agg_country_daily') }}
    where country_code = 'US' and is_complete and corrected_error_share is not null

),

shared as (select india.local_date from india inner join us on india.local_date = us.local_date),

operators as (

    select
        ba_code as forecast,
        local_date,
        abs(corrected_error_mwh) / corrected_demand_mwh as energy_error_share
    from {{ ref('agg_ba_daily') }}
    where ba_code in ('PJM', 'MISO', 'ERCO') and hours_compared >= 23 and corrected_demand_mwh > 0

),

together as (

    select 'India' as forecast, * from india
    union all
    select 'US, all ranked operators', * from us
    union all
    select * from operators

)

select
    together.forecast,
    count(*) as days,
    round(100 * avg(together.energy_error_share), 2) as average_miss_pct
from together
inner join shared on together.local_date = shared.local_date
group by together.forecast
order by average_miss_pct
