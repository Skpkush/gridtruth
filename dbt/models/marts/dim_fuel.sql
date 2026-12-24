-- One row per EIA energy source.
select
    fuel_code,
    fuel_name,
    case
        when fuel_code in ('BAT', 'PS', 'OES', 'UES') then 'storage'
        when fuel_code in ('WND', 'SUN', 'WAT', 'GEO', 'WNB', 'SNB') then 'renewable'
        when fuel_code in ('COL', 'NG', 'OIL') then 'fossil'
        when fuel_code = 'NUC' then 'nuclear'
        else 'other'
    end as fuel_group
from {{ ref('seed_fuel') }}
