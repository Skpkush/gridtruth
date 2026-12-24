-- Joining to dim_ba by date must neither drop nor repeat an hour.
with expected as (
    select count(distinct ba_code, period_utc) as hours 
    from {{ ref('int_demand_versions') }}
    where not is_region and local_date >= date '2022-01-01'
),
actual as (
    select count(*) as hours from {{ ref('fct_demand_hourly') }}
)
select expected.hours as expected_hours, actual.hours as actual_hours
from expected cross join actual
where expected.hours <> actual.hours
