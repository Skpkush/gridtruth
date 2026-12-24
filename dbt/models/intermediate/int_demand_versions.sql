{{
    config(
        materialized='incremental',
        incremental_strategy='merge',
        unique_key=['ba_code', 'series', 'period_utc', 'version_no'],
        liquid_clustered_by=['period_utc', 'ba_code'],
    )
}}
-- One row per distinct value an operator or region published for an hour and series.
-- A value that goes A, B, A has three versions.

with loads as (

    select * from {{ ref('stg_eia__demand') }}

    {% if is_incremental() %}
    -- Rebuild the whole history of every hour seen in recent loads, or the version chain
    -- breaks. Seven days also covers a file that reached the warehouse late. Raw rows are
    -- never removed, so an hour can only gain versions and merging on version_no is safe.
    where (ba_code, series, period_utc) in (
        select distinct ba_code, series, period_utc
        from {{ ref('stg_eia__demand') }}
        where ingested_at >= (select max(last_seen_at) - interval 7 days from {{ this }})
    )
    {% endif %}

),

compared as (

    select
        *,
        row_number() over (
            partition by ba_code, series, period_utc order by ingested_at
        ) as load_no,
        lag(value_mwh) over (
            partition by ba_code, series, period_utc order by ingested_at
        ) as value_in_previous_load
    from loads

),

numbered as (

    select
        *,
        sum(
            case when load_no = 1 or value_mwh is distinct from value_in_previous_load then 1 else 0 end
        ) over (
            partition by ba_code, series, period_utc order by ingested_at
        ) as version_no
    from compared

),

versions as (

    select
        ba_code,
        is_region,
        series,
        period_utc,
        local_date,
        cast(version_no as int) as version_no,
        value_mwh,
        min(ingested_at) as valid_from,
        max(ingested_at) as last_seen_at
    from numbered
    group by ba_code, is_region, series, period_utc, local_date, version_no, value_mwh

)

select
    *,
    lag(value_mwh) over (
        partition by ba_code, series, period_utc order by version_no
    ) as previous_value_mwh,
    lead(valid_from) over (
        partition by ba_code, series, period_utc order by version_no
    ) as valid_to,
    lead(valid_from) over (
        partition by ba_code, series, period_utc order by version_no
    ) is null as is_current
from versions
