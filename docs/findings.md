# Findings

Data to 23 December 2026. Each finding comes from a saved query in `dbt/analyses/`. To run
one, from `dbt/`: `dbt show --target prod --select <query name> --limit 10`.
Without `--target prod` it reads the development tables, which can be out of date.

"Miss" is the sum of absolute errors divided by the sum of demand, for ranked operators.

## 1. The rise in the published miss comes from reporting faults

| Year | As published | Known faults put right | Published, without SPP and California |
|---|---|---|---|
| 2022 | 3.33% | 3.24% | 3.28% |
| 2023 | 3.27% | 3.09% | 3.15% |
| 2024 | 3.34% | 3.09% | 3.19% |
| 2025 | 3.80% | 3.13% | 3.20% |
| 2026 | 4.02% | 3.18% | 3.20% |

- **California, confirmed.** Its demand was one hour late from June 2022 to 2 December 2025. It also
  includes battery charging, which the forecast leaves out. Corrected, its miss is between 2.2% and
  2.8% in every year, against 9.4% as published in 2026.
- **SPP, checked by another project for 2025.** The published forecast stepped up in the first hour of
  7 May 2025 while demand did not. It was too high in 44.6% of hours in the four weeks before, and
  88.1% in the four weeks from that day. 3 May 2025 shows the same jump for one day, and is left
  out of both sides. SPP leaves the corrected figure from 7 May 2025.
- **PJM, likely.** Moving its forecast one hour later cuts the miss by about 1 percentage point in every year,
  for example from 3.5% to 2.5% in 2026.
- **Associated Electric, likely.** Since 1 September 2026, moving its forecast one hour earlier cuts
  the miss from 3.5% to 1.2%.

The last two are not applied to any figure.

**Queries:** `finding_1_the_rise_is_a_reporting_fault`, `finding_1b_spp_forecast_step`,
`finding_1c_california_batteries`, `finding_1d_pjm_and_aeci_timing`.

**Evidence, credit and limits:** [decision 005](decisions/005-reporting-faults.md).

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
