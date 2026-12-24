-- One row per operator and hour where demand and forecast are both usable.
-- Error is actual minus forecast, so a positive number is an under-forecast.
-- The weather part uses slopes learned from earlier years only. It is null for 2022, which has
-- no earlier year, and where weather is missing.
with errors as (

    select
        demand.ba_code,
        demand.period_utc,
        demand.ba_key,
        demand.local_date,
        demand.local_hour,
        demand.demand_mwh,
        demand.forecast_mwh,
        demand.demand_mwh - demand.forecast_mwh as error_mwh,
        ba.is_forecast_comparable as is_rankable,
        weather.temperature_miss_c,
        fit.cooling_mwh_per_c * weather.cooling_miss_c
            + fit.heating_mwh_per_c * weather.heating_miss_c as weather_error_mwh
    from {{ ref('fct_demand_hourly') }} as demand
    inner join {{ ref('dim_ba') }} as ba on demand.ba_key = ba.ba_key
    inner join {{ ref('dim_date') }} as days on demand.local_date = days.date_day
    left join {{ ref('int_weather_miss') }} as weather
        on demand.ba_code = weather.ba_code and demand.period_utc = weather.period_utc
    left join {{ ref('int_weather_fit') }} as fit
        on demand.ba_code = fit.ba_code
        and days.season = fit.season
        and year(demand.local_date) = fit.test_year
    where demand.demand_quality = 'ok' and demand.forecast_quality = 'ok'

)

select
    ba_code,
    period_utc,
    ba_key,
    local_date,
    local_hour,
    demand_mwh,
    forecast_mwh,
    error_mwh,
    abs(error_mwh) as absolute_error_mwh,
    is_rankable,
    temperature_miss_c,
    weather_error_mwh,
    error_mwh - weather_error_mwh as unexplained_error_mwh
from errors
