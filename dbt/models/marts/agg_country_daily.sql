-- One row per country and local day: how far the day-ahead forecast of the day's energy was off.
-- US operators are added up before the error is taken, so misses in opposite directions cancel,
-- as they do in India's single national figure. Averaging operators would make the US look worse.
with us as (

    select
        daily.local_date,
        sum(daily.compared_demand_mwh) as energy_mwh,
        abs(sum(daily.error_mwh)) / sum(daily.compared_demand_mwh) as energy_error_share,
        abs(sum(daily.corrected_error_mwh)) / sum(daily.corrected_demand_mwh) as corrected_error_share
    from {{ ref('agg_ba_daily') }} as daily
    inner join {{ ref('dim_ba') }} as ba on daily.ba_code = ba.ba_code and ba.is_current
    where ba.ranking_group = 'ranked'
    group by daily.local_date
    having sum(daily.compared_demand_mwh) > 0

),

countries as (

    select
        'US' as country_code,
        local_date,
        energy_mwh,
        energy_error_share,
        corrected_error_share,
        cast(null as double) as shortage_share,
        -- A day is left out when large operators are missing, as on most clock-change days.
        energy_mwh >= 0.8 * avg(energy_mwh) over (
            order by local_date rows between 14 preceding and 14 following
        ) as is_complete
    from us
    union all
    select
        'IN' as country_code,
        local_date,
        energy_met_mwh as energy_mwh,
        energy_error_share,
        cast(null as double) as corrected_error_share,
        energy_shortage_mwh / (energy_met_mwh + energy_shortage_mwh) as shortage_share,
        energy_error_share is not null as is_complete
    from {{ ref('fct_india_daily') }}

)

select
    countries.country_code,
    countries.local_date,
    countries.energy_mwh,
    countries.energy_error_share,
    countries.corrected_error_share,
    countries.shortage_share,
    holidays.holiday_name,
    countries.is_complete
from countries
left join {{ ref('seed_holiday') }} as holidays
    on countries.country_code = holidays.country_code and countries.local_date = holidays.holiday_date
