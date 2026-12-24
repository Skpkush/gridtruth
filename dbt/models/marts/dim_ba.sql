-- One row per operator per status, dated from EIA's activation and retirement dates.
with seed as (

    select * from {{ ref('seed_balancing_authority') }}

),

statuses as (

    select *, 'not_yet_active' as status, date '1900-01-01' as valid_from, activated_on as valid_to
    from seed
    where activated_on is not null

    union all

    select *, 'active', coalesce(activated_on, date '1900-01-01'), retired_on
    from seed

    union all

    select *, 'retired', retired_on, cast(null as date)
    from seed
    where retired_on is not null

)

select
    {{ dbt_utils.generate_surrogate_key(['statuses.ba_code', 'statuses.valid_from']) }} as ba_key,
    statuses.ba_code,
    statuses.ba_name,
    statuses.region_code,
    regions.region_name,
    statuses.clock_zone,
    statuses.is_generation_only,
    statuses.is_forecast_comparable,
    -- Only ranked operators may appear in a best or worst list. See decision 003.
    case
        when not statuses.is_forecast_comparable then 'not_comparable'
        when statuses.needs_check then 'check_first'
        else 'ranked'
    end as ranking_group,
    statuses.status,
    statuses.valid_from,
    statuses.valid_to,
    statuses.valid_to is null as is_current
from statuses
left join {{ ref('seed_region') }} as regions on statuses.region_code = regions.region_code
