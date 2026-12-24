-- One row per operator or region, hour, fuel and load.
select
    respondent as ba_code,
    to_timestamp(concat(period, ':00:00Z')) as period_utc,
    fueltype as fuel_code,
    try_cast(value as double) as value_mwh,
    ingested_at,
    source_file
from {{ source('raw', 'raw_eia_fuel') }}
{{ recent_only('period') }}
qualify row_number() over (
    partition by respondent, period, fueltype, ingested_at
    order by try_cast(value as double) desc nulls last
) = 1
