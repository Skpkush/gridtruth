-- Warns when an operator's forecast sits an hour off demand two months running and nobody has
-- written it down in seed_reporting_fault. A warning, not a failure: EIA has to fix the numbers.
{{ config(severity='warn') }}
select now.ba_code, now.month_start, now.timing
from {{ ref('agg_timing_check') }} as now
inner join {{ ref('agg_timing_check') }} as before
    on now.ba_code = before.ba_code
    and now.month_start = add_months(before.month_start, 1)
    and now.timing = before.timing
left anti join {{ ref('seed_reporting_fault') }} as known on now.ba_code = known.ba_code
where now.timing in ('forecast_early', 'forecast_late')
