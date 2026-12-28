-- Finding 1, evidence: PJM's and AECI's misses fall when their forecast is moved by one hour.
-- This is a pattern, not confirmed by either operator, so it is not applied anywhere.
-- Run with: dbt show --target prod --select finding_1d_pjm_and_aeci_timing --limit 10
with moved as (

    select
        errors.ba_code,
        errors.local_date,
        errors.demand_mwh,
        errors.absolute_error_mwh,
        abs(errors.demand_mwh - other.forecast_mwh) as moved_error_mwh
    from {{ ref('fct_forecast_error') }} as errors
    inner join {{ ref('fct_forecast_error') }} as other
        on errors.ba_code = other.ba_code
        -- PJM's forecast is an hour early and AECI's an hour late.
        and errors.period_utc = other.period_utc + make_interval(0, 0, 0, 0, case errors.ba_code when 'PJM' then 1 else -1 end)
    where errors.ba_code = 'PJM'
        or (errors.ba_code = 'AECI' and errors.local_date >= date '2026-09-01')

)

select
    ba_code,
    year(local_date) as year,
    round(100 * sum(absolute_error_mwh) / sum(demand_mwh), 1) as miss_pct,
    round(100 * sum(moved_error_mwh) / sum(demand_mwh), 1) as miss_pct_if_moved
from moved
where local_date <= date '2026-12-23'
group by ba_code, year(local_date)
order by ba_code, year
