-- Warns about days between the first and last report with no forecast error.
{{ config(severity='warn') }}
with reported as (
    select local_date from {{ ref('fct_india_daily') }} where energy_error_share is not null
),
span as (
    select min(local_date) as first_day, max(local_date) as last_day from reported
)
select days.date_day
from {{ ref('dim_date') }} as days
inner join span on days.date_day between span.first_day and span.last_day
left anti join reported on days.date_day = reported.local_date
