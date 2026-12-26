-- Finding 2: a wrong temperature forecast explains little of the miss at a typical operator.
-- Run with: dbt show --target prod --select finding_2_weather_explains_little
with operators as (

    select
        errors.ba_code,
        1 - var_pop(unexplained_error_mwh) / var_pop(error_mwh) as explained_share
    from {{ ref('fct_forecast_error') }} as errors
    inner join {{ ref('dim_ba') }} as ba on errors.ba_key = ba.ba_key
    where ba.ranking_group = 'ranked'
        and errors.weather_error_mwh is not null
        and errors.local_date <= date '2026-12-23'
    group by errors.ba_code

)

select
    count(*) as operators,
    round(100 * median(explained_share), 1) as typical_pct,
    round(100 * max(explained_share), 1) as highest_pct,
    max_by(ba_code, explained_share) as highest_operator,
    count_if(explained_share < 0) as below_zero
from operators
