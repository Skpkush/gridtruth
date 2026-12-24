{{ config(severity='error') }}
-- Hourly demand summed by local day must be within 0.1% of EIA's published daily total.
-- Skipped: days with a missing hour, which EIA fills with an estimate in its total, and
-- 6 November to 31 December 2025, where EIA's two sources disagree (decision 001).
with latest as (
    select ba_code, period_utc, local_date, max_by(value_mwh, ingested_at) as value_mwh
    from {{ ref('stg_eia__demand') }}
    where series = 'demand' and ba_code in (select ba_code from {{ ref('seed_eia_daily_demand') }})
    group by ba_code, period_utc, local_date
),
days as (
    select
        latest.ba_code,
        latest.local_date,
        sum(latest.value_mwh) as our_mwh,
        count(latest.value_mwh) as hours,
        any_value(timestampdiff(
            hour,
            to_utc_timestamp(cast(latest.local_date as timestamp), ba.clock_zone),
            to_utc_timestamp(cast(date_add(latest.local_date, 1) as timestamp), ba.clock_zone)
        )) as expected_hours
    from latest
    inner join {{ ref('seed_balancing_authority') }} as ba on latest.ba_code = ba.ba_code
    group by latest.ba_code, latest.local_date
)
select days.*, eia.demand_mwh as eia_mwh
from days
inner join {{ ref('seed_eia_daily_demand') }} as eia
    on days.ba_code = eia.ba_code and days.local_date = eia.local_date
where days.hours = days.expected_hours
    and days.local_date not between '2025-11-06' and '2025-12-31'
    and abs(days.our_mwh - eia.demand_mwh) > 0.001 * eia.demand_mwh
