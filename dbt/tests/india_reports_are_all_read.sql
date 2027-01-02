-- Warns about reports that could not be fetched or read, where no other report covers the day.
{{ config(severity='warn') }}
select reports.title, reports.report_date, reports.problem
from {{ ref('stg_india__forecast_error') }} as reports
left anti join {{ ref('fct_india_daily') }} as days
    on reports.report_date = days.local_date and days.energy_error_share is not null
where reports.problem is not null
