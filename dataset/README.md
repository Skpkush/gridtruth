---
license: other
license_name: us-government-public-domain
license_link: https://www.eia.gov/about/copyrights_reuse.php
pretty_name: US hourly electricity demand, every published version
tags: [energy, electricity, time-series, data-quality, revisions]
configs:
  - config_name: default
    data_files: data/demand_versions.parquet
---

# US hourly electricity demand, every published version

The US Energy Information Administration (EIA) publishes hourly demand for each grid operator,
then changes some of the values later. It does not publish the earlier ones. This dataset keeps
every value we saw and when we saw it. It is updated weekly.

**One row is** one distinct value published for one operator and hour.

| Column | Meaning |
|---|---|
| `ba_code`, `ba_name` | Grid operator (EIA calls it a balancing authority) |
| `period_utc` | End of the hour, in UTC |
| `version_no` | 1 for the first value seen, 2 for the next, and so on |
| `demand_mwh` | The value published |
| `previous_demand_mwh`, `change_mwh` | The value it replaced, and the difference. Empty for version 1 |
| `first_seen_at`, `replaced_at` | When a load first held this value, and when a load first held the next |
| `is_current` | True for the latest value |

## Know before you use it

- It starts on 22 December 2026. There is no earlier revision history to recover.
- Only hours first captured within 48 hours of ending are included.
- Changes more than 35 days after the hour are not seen.
- Times are when we collected, not when EIA published. A value that came and went between two
  collections is missed, and a late collection can miss the first value.
- Values are as reported, including obvious errors.

## Source

EIA, Form EIA-930. Code: <https://github.com/Skpkush/gridtruth>. Not affiliated with EIA.
