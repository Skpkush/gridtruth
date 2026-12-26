# Findings

Data to 23 December 2026. Each finding comes from a saved query in `dbt/analyses/`. To run
one, from `dbt/`: `dbt show --target prod --select <query name> --limit 10`.
Without `--target prod` it reads the development tables, which can be out of date.

"Miss" is the sum of absolute errors divided by the sum of demand, for ranked operators.

## 1. Two operators explain the rise in the published miss

| Year | Published miss | Without SPP and California |
|---|---|---|
| 2022 | 3.33% | 3.28% |
| 2023 | 3.27% | 3.15% |
| 2024 | 3.34% | 3.19% |
| 2025 | 3.80% | 3.20% |
| 2026 | 4.02% | 3.20% |

- **SPP:** the forecast stepped up on 7 May 2025 while demand did not. It was too high in 44.6%
  of hours in the four weeks before, and 88.1% in the four weeks from that day. 3 May 2025 shows
  the same jump for one day, and is left out of both sides.
- **California:** in 2026 the hourly miss follows battery charging (correlation 0.96). Without
  charging in demand, the miss is 2.8% instead of 9.4%.

**Queries:** `finding_1_two_operators_drive_the_rise`, `finding_1b_spp_forecast_step`,
`finding_1c_california_batteries`.

**Limit:** the cause is our inference. We found no notice from SPP, California or EIA that
confirms it. Charging is read from the category "Other", which can hold other sources too.

## 2. Temperature surprises explain little of the miss

For the typical one of 43 ranked operators, 1.8% of the error's variance. The highest is TVA,
at 10.5%. Twelve operators score below zero, so the pattern did not carry over to later years.

**Query:** `finding_2_weather_explains_little`. **Method:** [decision 004](decisions/004-weather-model.md).

**Limit:** one global weather model, temperature only.

## 3. First-published demand does change

This number is not ready to quote. Tracking began on 22 December 2026. By 25 December, 1,265 of
4,664 tracked hours had changed (27.1%). The rate depends on how soon each hour was first
collected, and recent hours can still change.

**Query:** `finding_3_first_numbers_change`.

**Limit:** only changes within 35 days are seen, and late collections miss first values.
