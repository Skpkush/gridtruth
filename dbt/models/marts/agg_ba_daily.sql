-- One row per operator and local day, for Power BI. To combine days or operators, add up the
-- MWh and hour columns first and divide after; averaging the ratios gives a wrong answer.
with demand as (

    select
        ba_code,
        ba_key,
        local_date,
        cast(count_if(demand_quality = 'ok') as int) as hours_with_demand,
        cast(count_if(demand_quality in ('zero', 'negative', 'spike')) as int) as hours_with_bad_demand,
        sum(case when demand_quality = 'ok' then demand_mwh end) as demand_mwh,
        cast(count_if(is_revision_tracked) as int) as hours_tracked,
        cast(count_if(is_revision_tracked and demand_versions > 1) as int) as hours_revised
    from {{ ref('fct_demand_hourly') }}
    group by ba_code, ba_key, local_date

),

errors as (

    select
        ba_code,
        local_date,
        cast(count(*) as int) as hours_compared,
        sum(demand_mwh) as compared_demand_mwh,
        sum(error_mwh) as error_mwh,
        sum(absolute_error_mwh) as absolute_error_mwh,
        max(demand_mwh) as peak_demand_mwh,
        max_by(error_mwh, demand_mwh) as peak_hour_error_mwh
    from {{ ref('fct_forecast_error') }}
    group by ba_code, local_date

),

corrected as (

    select
        ba_code,
        local_date,
        cast(count(*) as int) as hours_corrected,
        sum(demand_mwh) as corrected_demand_mwh,
        sum(error_mwh) as corrected_error_mwh,
        sum(absolute_error_mwh) as corrected_absolute_error_mwh
    from {{ ref('fct_forecast_error_corrected') }}
    group by ba_code, local_date

)

select
    demand.ba_code,
    demand.local_date,
    demand.ba_key,
    cast(timestampdiff(
        hour,
        to_utc_timestamp(cast(demand.local_date as timestamp), ba.clock_zone),
        to_utc_timestamp(cast(date_add(demand.local_date, 1) as timestamp), ba.clock_zone)
    ) as int) as hours_in_day,
    demand.hours_with_demand,
    demand.hours_with_bad_demand,
    demand.demand_mwh,
    coalesce(errors.hours_compared, 0) as hours_compared,
    errors.compared_demand_mwh,
    errors.error_mwh,
    errors.absolute_error_mwh,
    errors.absolute_error_mwh / errors.compared_demand_mwh as wape,
    errors.error_mwh / errors.compared_demand_mwh as bias,
    errors.peak_demand_mwh,
    errors.peak_hour_error_mwh,
    demand.hours_tracked,
    demand.hours_revised,
    coalesce(corrected.hours_corrected, 0) as hours_corrected,
    corrected.corrected_demand_mwh,
    corrected.corrected_error_mwh,
    corrected.corrected_absolute_error_mwh
from demand
inner join {{ ref('dim_ba') }} as ba on demand.ba_key = ba.ba_key
left join errors on demand.ba_code = errors.ba_code and demand.local_date = errors.local_date
left join corrected on demand.ba_code = corrected.ba_code and demand.local_date = corrected.local_date
