-- fct_forecast_error with the known reporting faults in seed_reporting_fault put right.
-- The published table stays as it is, so both answers can be compared. Only faults checked
-- against an operator's own data are applied; the ones that are only a pattern are not.
with faults as (

    select * from {{ ref('seed_reporting_fault') }} where is_applied

),

published as (

    select ba_code, period_utc, 'demand' as series, demand_mwh as value_mwh
    from {{ ref('fct_demand_hourly') }}
    where demand_quality = 'ok'
    union all
    select ba_code, period_utc, 'forecast', forecast_mwh
    from {{ ref('fct_demand_hourly') }}
    where forecast_quality = 'ok'
    union all
    -- Batteries sit in "Other", which goes below zero when they charge.
    (
        select ba_code, period_utc, 'other_fuel', value_mwh
        from {{ ref('stg_eia__fuel') }}
        where fuel_code = 'OTH'
            and ba_code in (select ba_code from faults where fix = 'remove_charging')
        qualify row_number() over (partition by ba_code, period_utc order by ingested_at desc) = 1
    )

),

moved as (

    select
        published.ba_code,
        published.series,
        published.period_utc + make_dt_interval(0, coalesce(shift.shift_hours, 0)) as period_utc,
        published.value_mwh,
        shift.ba_code is not null as is_moved
    from published
    left join faults as shift
        on shift.fix = 'shift'
        and published.ba_code = shift.ba_code
        and published.series = shift.series
        and published.period_utc between shift.first_hour_utc and coalesce(shift.last_hour_utc, timestamp '9999-01-01')
    left anti join faults as gone
        on gone.fix = 'leave_out'
        and published.ba_code = gone.ba_code
        and published.series = gone.series
        and published.period_utc between gone.first_hour_utc and coalesce(gone.last_hour_utc, timestamp '9999-01-01')
    -- Where a late stretch begins, a moved hour can land on one that was on time.
    qualify row_number() over (
        partition by published.ba_code, published.series,
            published.period_utc + make_dt_interval(0, coalesce(shift.shift_hours, 0))
        order by shift.ba_code is not null desc
    ) = 1

),

hours as (

    select
        demand.ba_code,
        demand.period_utc,
        demand.is_moved or forecast.is_moved as is_hour_moved,
        charging.ba_code is not null as is_charging_removed,
        -- With charging removed, an hour with no battery figure has no corrected demand.
        case
            when charging.ba_code is null then demand.value_mwh
            else demand.value_mwh - greatest(-other_fuel.value_mwh, 0)
        end as demand_mwh,
        forecast.value_mwh as forecast_mwh
    from moved as demand
    inner join moved as forecast
        on demand.ba_code = forecast.ba_code
        and demand.period_utc = forecast.period_utc
        and forecast.series = 'forecast'
    left join faults as charging
        on charging.fix = 'remove_charging' and demand.ba_code = charging.ba_code
    left join moved as other_fuel
        on demand.ba_code = other_fuel.ba_code
        and demand.period_utc = other_fuel.period_utc
        and other_fuel.series = 'other_fuel'
    where demand.series = 'demand'

)

select
    hours.ba_code,
    hours.period_utc,
    ba.ba_key,
    to_date(from_utc_timestamp(hours.period_utc - interval 1 hour, ba.clock_zone)) as local_date,
    cast(hour(from_utc_timestamp(hours.period_utc - interval 1 hour, ba.clock_zone)) as int) as local_hour,
    hours.demand_mwh,
    hours.forecast_mwh,
    hours.demand_mwh - hours.forecast_mwh as error_mwh,
    abs(hours.demand_mwh - hours.forecast_mwh) as absolute_error_mwh,
    hours.is_hour_moved,
    hours.is_charging_removed
from hours
inner join {{ ref('dim_ba') }} as ba
    on hours.ba_code = ba.ba_code
    and to_date(from_utc_timestamp(hours.period_utc - interval 1 hour, ba.clock_zone)) >= ba.valid_from
    and (
        to_date(from_utc_timestamp(hours.period_utc - interval 1 hour, ba.clock_zone)) < ba.valid_to
        or ba.valid_to is null
    )
where hours.demand_mwh is not null
