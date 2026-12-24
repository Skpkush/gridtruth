-- One row per local clock hour, named by its start.
select
    cast(id as int) as local_hour,
    concat(lpad(id, 2, '0'), ':00') as hour_label,
    case
        when id < 6 then 'night'
        when id < 12 then 'morning'
        when id < 17 then 'afternoon'
        when id < 22 then 'evening'
        else 'night'
    end as part_of_day
from range(24)
