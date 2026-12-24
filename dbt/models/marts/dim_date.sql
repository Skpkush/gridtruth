-- One row per calendar day.
with days as (
    select explode(sequence(date '2022-01-01', date '2027-12-31', interval 1 day)) as date_day
)
select
    date_day,
    cast(year(date_day) as int) as year_number,
    cast(quarter(date_day) as int) as quarter_number,
    cast(month(date_day) as int) as month_number,
    date_format(date_day, 'MMMM') as month_name,
    cast(date_trunc('month', date_day) as date) as month_start,
    cast(weekday(date_day) + 1 as int) as iso_weekday,
    date_format(date_day, 'EEEE') as weekday_name,
    weekday(date_day) >= 5 as is_weekend,
    case
        when month(date_day) in (12, 1, 2) then 'winter'
        when month(date_day) in (3, 4, 5) then 'spring'
        when month(date_day) in (6, 7, 8) then 'summer'
        else 'autumn'
    end as season
from days
