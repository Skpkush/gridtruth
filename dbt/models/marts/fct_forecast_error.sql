-- One row per operator and hour where demand and forecast are both usable.
-- Error is actual minus forecast, so a positive number is an under-forecast.
select
    demand.ba_code,
    demand.period_utc,
    demand.ba_key,
    demand.local_date,
    demand.local_hour,
    demand.demand_mwh,
    demand.forecast_mwh,
    demand.demand_mwh - demand.forecast_mwh as error_mwh,
    abs(demand.demand_mwh - demand.forecast_mwh) as absolute_error_mwh,
    ba.is_forecast_comparable as is_rankable
from {{ ref('fct_demand_hourly') }} as demand
inner join {{ ref('dim_ba') }} as ba on demand.ba_key = ba.ba_key
where demand.demand_quality = 'ok' and demand.forecast_quality = 'ok'
