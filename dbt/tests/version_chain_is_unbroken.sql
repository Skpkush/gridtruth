-- Each version must end exactly when the next begins, numbered from 1, with one current version.
with chained as (
    select
        *,
        lead(valid_from) over (partition by ba_code, series, period_utc order by version_no) as next_from,
        row_number() over (partition by ba_code, series, period_utc order by valid_from) as expected_no,
        count_if(is_current) over (partition by ba_code, series, period_utc) as current_versions
    from {{ ref('int_demand_versions') }}
)
select *
from chained
where valid_to is distinct from next_from
    or version_no <> expected_no
    or current_versions <> 1
    or last_seen_at < valid_from
    or last_seen_at >= valid_to
