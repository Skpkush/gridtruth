-- The highest plausible hourly value per operator and series. EIA uses 1.5 times the past
-- maximum, but one huge error then raises the limit for good. The 99.9th percentile does not move.
select
    ba_code,
    series,
    1.5 * percentile(value_mwh, 0.999) as max_plausible_mwh
from {{ ref('int_demand_versions') }}
where is_current and value_mwh > 0
group by ba_code, series
