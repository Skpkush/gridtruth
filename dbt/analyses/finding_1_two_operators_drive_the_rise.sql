-- Finding 1: the national miss rose from 2024 to 2026, but not without SPP and California.
-- Run with: dbt show --target prod --select finding_1_two_operators_drive_the_rise --limit 10
select
    year(errors.local_date) as year,
    round(100 * sum(absolute_error_mwh) / sum(demand_mwh), 2) as miss_pct,
    round(100 * sum(case when errors.ba_code not in ('SWPP', 'CISO') then absolute_error_mwh end)
        / sum(case when errors.ba_code not in ('SWPP', 'CISO') then demand_mwh end), 2) as miss_pct_without_both,
    round(100 * sum(case when errors.ba_code = 'SWPP' then error_mwh end)
        / sum(case when errors.ba_code = 'SWPP' then demand_mwh end), 2) as spp_lean_pct,
    round(100 * sum(case when errors.ba_code = 'CISO' then error_mwh end)
        / sum(case when errors.ba_code = 'CISO' then demand_mwh end), 2) as california_lean_pct
from {{ ref('fct_forecast_error') }} as errors
inner join {{ ref('dim_ba') }} as ba on errors.ba_key = ba.ba_key
where ba.ranking_group = 'ranked' and errors.local_date <= date '2026-12-23'
group by year(errors.local_date)
order by year
