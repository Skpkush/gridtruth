-- One row per operator and hour, holding the latest published values.
{% set quality %}
    case
        when {value} is null then 'missing'
        when {value} < 0 then 'negative'
        when {value} = 0 then 'zero'
        when {value} >= {limit} then 'spike'
        else 'ok'
    end
{% endset %}

with hours as (

    select
        ba_code,
        period_utc,
        local_date,
        max(case when series = 'demand' and is_current then value_mwh end) as demand_mwh,
        max(case when series = 'forecast' and is_current then value_mwh end) as forecast_mwh,
        max(case when series = 'net_generation' and is_current then value_mwh end) as net_generation_mwh,
        min(case when series = 'demand' then valid_from end) as demand_first_captured_at,
        cast(coalesce(max(case when series = 'demand' then version_no end), 0) as int) as demand_versions
    from {{ ref('int_demand_versions') }}
    -- History starts at midnight UTC, which is still 31 December 2021 in the US.
    where not is_region and local_date >= date '2022-01-01'
    group by ba_code, period_utc, local_date

)

select
    hours.ba_code,
    hours.period_utc,
    ba.ba_key,
    hours.local_date,
    cast(hour(from_utc_timestamp(hours.period_utc - interval 1 hour, ba.clock_zone)) as int) as local_hour,
    hours.demand_mwh,
    hours.forecast_mwh,
    hours.net_generation_mwh,
    {{ quality.replace('{value}', 'hours.demand_mwh').replace('{limit}', 'demand_limit.max_plausible_mwh') }} as demand_quality,
    {{ quality.replace('{value}', 'hours.forecast_mwh').replace('{limit}', 'forecast_limit.max_plausible_mwh') }} as forecast_quality,
    hours.demand_first_captured_at,
    hours.demand_versions,
    -- History was loaded long after the fact, so its first capture is not the first published
    -- value. Revision rates may only count hours captured soon after they ended.
    coalesce(
        hours.demand_first_captured_at < hours.period_utc + interval 48 hours, false
    ) as is_revision_tracked
from hours
inner join {{ ref('dim_ba') }} as ba
    on hours.ba_code = ba.ba_code
    and hours.local_date >= ba.valid_from
    and (hours.local_date < ba.valid_to or ba.valid_to is null)
left join {{ ref('int_plausible_limits') }} as demand_limit
    on hours.ba_code = demand_limit.ba_code and demand_limit.series = 'demand'
left join {{ ref('int_plausible_limits') }} as forecast_limit
    on hours.ba_code = forecast_limit.ba_code and forecast_limit.series = 'forecast'
