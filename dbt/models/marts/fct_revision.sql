-- One row per change to a value after it was first captured.
select
    {{ dbt_utils.generate_surrogate_key(['versions.ba_code', 'versions.series', 'versions.period_utc', 'versions.version_no']) }} as revision_key,
    versions.ba_code,
    versions.period_utc,
    versions.series,
    versions.version_no,
    ba.ba_key,
    versions.local_date,
    versions.valid_from as revised_at,
    versions.previous_value_mwh,
    versions.value_mwh as new_value_mwh,
    versions.value_mwh - versions.previous_value_mwh as change_mwh,
    case
        when versions.previous_value_mwh is null then 'filled_in'
        when versions.value_mwh is null then 'withdrawn'
        else 'corrected'
    end as revision_kind,
    -- Negative when a forecast changed before its hour ended.
    cast(timestampdiff(minute, versions.period_utc, versions.valid_from) / 60 as double) as hours_after_period
from {{ ref('int_demand_versions') }} as versions
inner join {{ ref('dim_ba') }} as ba
    on versions.ba_code = ba.ba_code
    and versions.local_date >= ba.valid_from
    and (versions.local_date < ba.valid_to or ba.valid_to is null)
where versions.version_no > 1 and not versions.is_region
