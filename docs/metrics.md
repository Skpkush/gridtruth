# Metric definitions

One definition for each number in GridTruth. The web page, the Power BI report and the saved
queries all use these.

**Error** is actual demand minus the day-ahead forecast. Above zero, the forecast was too low.

| Metric | How it is calculated | Where | Do not |
|---|---|---|---|
| **Miss** (WAPE) | Sum of the size of each hourly error ÷ sum of demand | `agg_ba_daily`: `absolute_error_mwh`, `compared_demand_mwh` | Average the daily or operator percentages. Small operators would count as much as large ones |
| **Lean** (bias) | Sum of errors with their sign ÷ sum of demand | `agg_ba_daily`: `error_mwh` | Read a lean near zero as a good forecast. Highs and lows cancel |
| **Miss with faults put right** | Same as miss, after the fixes marked `is_applied` in `seed_reporting_fault` | `agg_ba_daily`: `corrected_*` | Use it without saying which faults are fixed |
| **Explained by weather** | 1 − variance of the unexplained error ÷ variance of the error | `fct_forecast_error`, `agg_weather_explained` | Add shares across operators, or read it as proof of a cause |
| **Later revised** | Tracked hours whose demand changed after we first saw it ÷ tracked hours | `agg_ba_daily`: `hours_revised`, `hours_tracked` | Quote it as final. Tracking began on 22 December 2026 |
| **Daily energy miss** | Size of (the day's actual energy − the day's forecast energy) ÷ actual energy, averaged over days | `agg_country_daily` | Compare it with the hourly miss above. Hours within a day cancel, so it is always smaller or equal for the same day |

## Who counts

- **Ranked operators** are the ones in national figures: `ranking_group = 'ranked'` in `dim_ba`.
  The others report a forecast and a demand that may not cover the same thing.
  [Why](decisions/003-excluded-operators.md).
- **A compared hour** has both a usable demand and a usable forecast. Zeros, negatives and spikes are left out.
- **A tracked hour** was first captured within 48 hours. Changes after 35 days are not seen.
- **A complete country day** has at least 80% of the usual US demand covered, or a readable error from Grid-India.

## Time

- `period_utc` is the **end** of the hour, in UTC.
- A day is the operator's own local day, taken from the start of the hour. India's day is India time.
