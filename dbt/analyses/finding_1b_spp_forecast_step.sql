-- Finding 1, evidence: SPP's forecast stepped up on 7 May 2025 while demand did not.
-- 3 May looks like a one-day trial of the same change, so it is left out of both sides.
-- Run with: dbt show --target prod --select finding_1b_spp_forecast_step
select
    case when local_date < date '2025-05-07' then 'four weeks before' else 'four weeks from 7 May' end as period,
    round(avg(demand_mwh)) as average_demand_mwh,
    round(avg(forecast_mwh)) as average_forecast_mwh,
    round(100 * sum(error_mwh) / sum(demand_mwh), 1) as lean_pct,
    round(100 * avg(case when error_mwh < 0 then 1 else 0 end), 1) as pct_hours_forecast_too_high
from {{ ref('fct_forecast_error') }}
where ba_code = 'SWPP'
    and local_date between date '2025-04-09' and date '2025-06-03'
    and local_date <> date '2025-05-03'
group by 1
order by 1
