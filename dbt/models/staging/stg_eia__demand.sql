-- One row per operator or region, hour, series and load.
with source as (

    select * from {{ source('raw', 'raw_eia_region') }}
    {{ recent_only('period') }}

),

clocks as (

    select ba_code, clock_zone, false as is_region from {{ ref('seed_balancing_authority') }}
    union all
    select region_code, clock_zone, true from {{ ref('seed_region') }}

),

typed as (

    select
        respondent as ba_code,
        to_timestamp(concat(period, ':00:00Z')) as period_utc,
        case type
            when 'D' then 'demand'
            when 'DF' then 'forecast'
            when 'NG' then 'net_generation'
        end as series,
        try_cast(value as double) as value_mwh,
        ingested_at,
        source_file
    from source

)

select
    typed.ba_code,
    clocks.is_region,
    typed.period_utc,
    -- period_utc is the end of the hour, so the hour's start decides its local day.
    to_date(from_utc_timestamp(typed.period_utc - interval 1 hour, clocks.clock_zone)) as local_date,
    typed.series,
    typed.value_mwh,
    typed.ingested_at,
    typed.source_file
from typed
left join clocks on typed.ba_code = clocks.ba_code
-- EIA can send an hour twice around clock changes. Keep the larger, so the choice is repeatable.
qualify row_number() over (
    partition by typed.ba_code, typed.period_utc, typed.series, typed.ingested_at
    order by typed.value_mwh desc nulls last
) = 1
