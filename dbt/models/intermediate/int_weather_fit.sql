-- One row per operator, season and test year: MWh of forecast error per degree of temperature
-- miss. Each year is judged with slopes learned only from the years before it.
with hours as (

    select
        demand.ba_code,
        year(demand.local_date) as local_year,
        days.season,
        demand.demand_mwh - demand.forecast_mwh as error_mwh,
        weather.cooling_miss_c,
        weather.heating_miss_c
    from {{ ref('fct_demand_hourly') }} as demand
    inner join {{ ref('int_weather_miss') }} as weather
        on demand.ba_code = weather.ba_code and demand.period_utc = weather.period_utc
    inner join {{ ref('dim_date') }} as days on demand.local_date = days.date_day
    where demand.demand_quality = 'ok' and demand.forecast_quality = 'ok'

),

test_years as (

    select distinct local_year as test_year from hours

),

moments as (

    select
        hours.ba_code,
        hours.season,
        test_years.test_year,
        count(*) as training_hours,
        count_if(cooling_miss_c <> 0) as cooling_hours,
        count_if(heating_miss_c <> 0) as heating_hours,
        var_pop(cooling_miss_c) as cc,
        var_pop(heating_miss_c) as hh,
        covar_pop(cooling_miss_c, heating_miss_c) as ch,
        covar_pop(cooling_miss_c, error_mwh) as ce,
        covar_pop(heating_miss_c, error_mwh) as he
    from hours
    inner join test_years on hours.local_year < test_years.test_year
    group by hours.ba_code, hours.season, test_years.test_year

),

usable as (

    -- A slope from a handful of hot winter hours would be noise, so it is set to zero.
    select *, cooling_hours >= 200 as fit_cooling, heating_hours >= 200 as fit_heating
    from moments

)

select
    ba_code,
    season,
    test_year,
    training_hours,
    case
        when fit_cooling and fit_heating then coalesce(try_divide(ce * hh - he * ch, cc * hh - ch * ch), 0)
        when fit_cooling then coalesce(try_divide(ce, cc), 0)
        else 0
    end as cooling_mwh_per_c,
    case
        when fit_cooling and fit_heating then coalesce(try_divide(he * cc - ce * ch, cc * hh - ch * ch), 0)
        when fit_heating then coalesce(try_divide(he, hh), 0)
        else 0
    end as heating_mwh_per_c
from usable
