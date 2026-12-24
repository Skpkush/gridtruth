-- Every operator with a forecast error needs mapped cities, and every mapped city needs weather.
select distinct 'operator without a city' as problem, e.ba_code as code
from {{ ref('fct_forecast_error') }} e
left join {{ ref('seed_ba_city') }} c on c.ba_code = e.ba_code
where c.ba_code is null
union all
select distinct 'city without weather', c.location_id
from {{ ref('seed_ba_city') }} c
left join (select distinct location_id from {{ ref('stg_weather__hourly') }}) w
    on w.location_id = c.location_id
where w.location_id is null
