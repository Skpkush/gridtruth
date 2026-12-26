-- Finding 3: how often demand changed after it was first captured. Early: tracking began on
-- 22 December 2026, so this answer moves with every load.
-- Run with: dbt show --target prod --select finding_3_first_numbers_change
select
    count(*) as hours_tracked,
    count_if(demand_versions > 1) as hours_changed,
    round(100 * count_if(demand_versions > 1) / count(*), 1) as changed_pct,
    max(local_date) as latest_day
from {{ ref('fct_demand_hourly') }}
where is_revision_tracked
