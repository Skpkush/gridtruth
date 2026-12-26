-- Finding 1, evidence: California's miss follows battery charging. Its batteries sit in the
-- fuel category "Other", which goes below zero when they charge.
-- Run with: dbt show --target prod --select finding_1c_california_batteries --limit 10
with other_fuel as (

    select period_utc, greatest(-value_mwh, 0) as charging_mwh
    from {{ ref('stg_eia__fuel') }}
    where ba_code = 'CISO' and fuel_code = 'OTH'
    qualify row_number() over (partition by period_utc order by ingested_at desc) = 1

)

select
    year(local_date) as year,
    round(avg(case when local_hour between 9 and 14 then error_mwh end)) as midday_error_mwh,
    round(avg(case when local_hour between 9 and 14 then charging_mwh end)) as midday_charging_mwh,
    round(corr(error_mwh, charging_mwh), 2) as correlation,
    round(100 * sum(absolute_error_mwh) / sum(demand_mwh), 1) as miss_pct,
    round(100 * sum(abs(error_mwh - charging_mwh)) / sum(demand_mwh - charging_mwh), 1) as miss_pct_without_charging
from {{ ref('fct_forecast_error') }}
inner join other_fuel using (period_utc)
where ba_code = 'CISO' and local_date <= date '2026-12-23'
group by year(local_date)
order by year
