-- The incremental table must agree with a full read of the raw data: same hours, same latest value.
with latest as (
    select ba_code, series, period_utc, value_mwh
    from {{ ref('stg_eia__demand') }}
    qualify row_number() over (partition by ba_code, series, period_utc order by ingested_at desc) = 1
),
current_versions as (
    select ba_code, series, period_utc, value_mwh from {{ ref('int_demand_versions') }} where is_current
)
select
    coalesce(latest.ba_code, current_versions.ba_code) as ba_code,
    coalesce(latest.series, current_versions.series) as series,
    coalesce(latest.period_utc, current_versions.period_utc) as period_utc,
    latest.value_mwh as latest_value,
    current_versions.value_mwh as version_value
from latest
full outer join current_versions
    on latest.ba_code = current_versions.ba_code
    and latest.series = current_versions.series
    and latest.period_utc = current_versions.period_utc
where latest.ba_code is null
    or current_versions.ba_code is null
    or latest.value_mwh is distinct from current_versions.value_mwh
