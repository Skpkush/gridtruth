-- Finding 1: the published national miss rose from 2024 to 2026. With known reporting faults put
-- right it did not. Leaving out both operators for every year gives the same answer.
-- Run with: dbt show --target prod --select finding_1_the_rise_is_a_reporting_fault --limit 10
with published as (

    select
        year(errors.local_date) as year,
        sum(absolute_error_mwh) / sum(demand_mwh) as miss,
        sum(case when errors.ba_code not in ('SWPP', 'CISO') then absolute_error_mwh end)
            / sum(case when errors.ba_code not in ('SWPP', 'CISO') then demand_mwh end) as miss_without_both
    from {{ ref('fct_forecast_error') }} as errors
    inner join {{ ref('dim_ba') }} as ba on errors.ba_key = ba.ba_key
    where ba.ranking_group = 'ranked' and errors.local_date <= date '2026-12-23'
    group by year(errors.local_date)

),

corrected as (

    select
        year(errors.local_date) as year,
        sum(absolute_error_mwh) / sum(demand_mwh) as miss,
        sum(case when errors.ba_code = 'CISO' then absolute_error_mwh end)
            / sum(case when errors.ba_code = 'CISO' then demand_mwh end) as california_miss
    from {{ ref('fct_forecast_error_corrected') }} as errors
    inner join {{ ref('dim_ba') }} as ba on errors.ba_key = ba.ba_key
    where ba.ranking_group = 'ranked' and errors.local_date <= date '2026-12-23'
    group by year(errors.local_date)

)

select
    published.year,
    round(100 * published.miss, 2) as published_miss_pct,
    round(100 * corrected.miss, 2) as corrected_miss_pct,
    round(100 * published.miss_without_both, 2) as published_miss_without_both_pct,
    round(100 * corrected.california_miss, 2) as california_corrected_miss_pct
from published
inner join corrected on published.year = corrected.year
order by published.year
