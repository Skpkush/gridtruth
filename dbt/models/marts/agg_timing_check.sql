-- One row per operator and month: does the forecast line up with demand, or an hour either side?
-- It compares hour-to-hour changes, so an operator that is always too high or low still passes.
-- "Early" means the forecast is stamped an hour before the demand it describes.
with hours as (

    select ba_code, period_utc, local_date, demand_mwh, forecast_mwh
    from {{ ref('fct_forecast_error') }}

),

changes as (

    select
        now.ba_code,
        now.period_utc,
        cast(date_trunc('month', now.local_date) as date) as month_start,
        now.demand_mwh - before.demand_mwh as demand_change,
        now.forecast_mwh - before.forecast_mwh as forecast_change
    from hours as now
    inner join hours as before
        on now.ba_code = before.ba_code
        and now.period_utc = before.period_utc + interval 1 hour

),

matches as (

    select
        now.ba_code,
        now.month_start,
        cast(count(*) as int) as hours_compared,
        corr(now.demand_change, now.forecast_change) as match_as_published,
        corr(now.demand_change, earlier.forecast_change) as match_if_forecast_early,
        corr(now.demand_change, later.forecast_change) as match_if_forecast_late
    from changes as now
    inner join changes as earlier
        on now.ba_code = earlier.ba_code
        and now.period_utc = earlier.period_utc + interval 1 hour
    inner join changes as later
        on now.ba_code = later.ba_code
        and now.period_utc = later.period_utc - interval 1 hour
    group by now.ba_code, now.month_start

)

select
    ba_code,
    month_start,
    hours_compared,
    match_as_published,
    match_if_forecast_early,
    match_if_forecast_late,
    case
        when hours_compared < 400 then 'too_few_hours'
        when greatest(match_if_forecast_early, match_if_forecast_late) < 0.7 then 'aligned_or_unclear'
        when match_if_forecast_early - match_as_published >= 0.1 then 'forecast_early'
        when match_if_forecast_late - match_as_published >= 0.1 then 'forecast_late'
        else 'aligned_or_unclear'
    end as timing
from matches
