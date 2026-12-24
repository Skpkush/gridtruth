-- One row per operator and year: how much of the forecast error the temperature miss explains.
-- Every hour is scored with slopes from earlier years, so a share below zero is possible. It
-- means the weather model made the error harder to explain, not easier.
select
    ba_code,
    cast(year(local_date) as int) as test_year,
    max(is_rankable) as is_rankable,
    cast(count(*) as int) as hours_scored,
    var_pop(error_mwh) as error_variance,
    var_pop(unexplained_error_mwh) as unexplained_variance,
    1 - try_divide(var_pop(unexplained_error_mwh), var_pop(error_mwh)) as weather_explained_share
from {{ ref('fct_forecast_error') }}
where weather_error_mwh is not null
group by ba_code, year(local_date)
