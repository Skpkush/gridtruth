-- One row per city, hour and load. Temperatures are model values, not station readings.
select
    location_id,
    to_timestamp(concat(period, ':00Z')) as observed_at_utc,
    model as weather_model,
    temperature_2m as temperature_c,
    temperature_2m_previous_day1 as temperature_predicted_24h_c,
    ingested_at,
    source_file
from {{ source('raw', 'raw_weather') }}
