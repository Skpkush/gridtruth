-- One row per day that Grid-India reported. Where a day was reported more than once, the newest
-- report wins. report_versions counts the different answers given for that day.
with errors as (

    select
        report_date,
        max_by(demand_label, struct(listed_on, ingested_at, file_path)) as demand_label,
        max_by(demand_error_share, struct(listed_on, ingested_at, file_path)) as demand_error_share,
        max_by(energy_error_share, struct(listed_on, ingested_at, file_path)) as energy_error_share,
        cast(count(distinct struct(demand_error_share, energy_error_share)) as int) as report_versions
    from {{ ref('stg_india__forecast_error') }}
    where problem is null
    group by report_date

),

supply as (

    select
        report_date,
        max_by(energy_met_mwh, struct(listed_on, ingested_at, file_path)) as energy_met_mwh,
        max_by(energy_shortage_mwh, struct(listed_on, ingested_at, file_path)) as energy_shortage_mwh,
        max_by(max_demand_met_mw, struct(listed_on, ingested_at, file_path)) as max_demand_met_mw
    from {{ ref('stg_india__power_supply') }}
    where problem is null
    group by report_date

)

select
    coalesce(errors.report_date, supply.report_date) as local_date,
    errors.demand_label,
    errors.demand_error_share,
    errors.energy_error_share,
    coalesce(errors.report_versions, 0) as report_versions,
    supply.energy_met_mwh,
    supply.energy_shortage_mwh,
    supply.max_demand_met_mw
from errors
full outer join supply on errors.report_date = supply.report_date
