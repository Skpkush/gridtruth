-- One row per operator and hour: how far the temperature was from the one predicted 24 hours
-- earlier. The split at 18 C matters because demand rises both when it gets hotter and when it
-- gets colder. A 2 C miss on a mild day changes little, and on a hot day a lot.
with latest as (

    select location_id, observed_at_utc, temperature_c, temperature_predicted_24h_c
    from {{ ref('stg_weather__hourly') }}
    {{ recent_only('observed_at_utc') }}
    qualify row_number() over (
        partition by location_id, observed_at_utc order by ingested_at desc, source_file desc
    ) = 1

),

cities as (

    select ba_code, location_id, population, count(*) over (partition by ba_code) as cities_expected
    from {{ ref('seed_ba_city') }}

),

misses as (

    select
        cities.ba_code,
        latest.observed_at_utc,
        cities.population,
        cities.cities_expected,
        latest.temperature_c,
        latest.temperature_predicted_24h_c,
        greatest(latest.temperature_c - 18, 0)
            - greatest(latest.temperature_predicted_24h_c - 18, 0) as cooling_miss_c,
        greatest(18 - latest.temperature_c, 0)
            - greatest(18 - latest.temperature_predicted_24h_c, 0) as heating_miss_c
    from latest
    inner join cities on latest.location_id = cities.location_id
    where latest.temperature_c is not null and latest.temperature_predicted_24h_c is not null

)

select
    ba_code,
    observed_at_utc as period_utc,
    sum(population * temperature_c) / sum(population) as temperature_c,
    sum(population * temperature_predicted_24h_c) / sum(population) as temperature_predicted_24h_c,
    sum(population * (temperature_c - temperature_predicted_24h_c)) / sum(population) as temperature_miss_c,
    sum(population * cooling_miss_c) / sum(population) as cooling_miss_c,
    sum(population * heating_miss_c) / sum(population) as heating_miss_c
from misses
group by ba_code, observed_at_utc
-- A missing city would shift the average, so the hour is left out instead.
having count(*) = max(cities_expected)
