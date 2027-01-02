-- One row per report and load. The errors are Grid-India's own, and carry no plus or minus sign.
select
    try_to_date(nullif(report_date, '')) as report_date,
    nullif(lower(demand_label), '') as demand_label,
    try_cast(replace(demand_day_ahead, '%', '') as double) / 100 as demand_error_share,
    try_cast(replace(demand_real_time, '%', '') as double) / 100 as demand_error_real_time_share,
    try_cast(replace(energy_day_ahead, '%', '') as double) / 100 as energy_error_share,
    try_cast(replace(energy_real_time, '%', '') as double) / 100 as energy_error_real_time_share,
    try_to_date(nullif(listed_on, '')) as listed_on,
    title,
    file_path,
    file_sha256,
    nullif(problem, '') as problem,
    ingested_at,
    source_file
from {{ source('raw', 'raw_india_forecast_error') }}
