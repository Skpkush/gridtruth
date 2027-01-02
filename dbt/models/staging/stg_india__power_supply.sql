-- One row per report and load. Energy is printed in million units; one unit is a kWh.
select
    try_to_date(nullif(report_date, '')) as report_date,
    try_cast(energy_met_mu as double) * 1000 as energy_met_mwh,
    try_cast(energy_shortage_mu as double) * 1000 as energy_shortage_mwh,
    try_cast(max_demand_met_mw as double) as max_demand_met_mw,
    try_to_date(nullif(listed_on, '')) as listed_on,
    title,
    file_path,
    file_sha256,
    nullif(problem, '') as problem,
    ingested_at,
    source_file
from {{ source('raw', 'raw_india_power_supply') }}
