{% docs __overview__ %}
# GridTruth

How wrong are US power-grid demand forecasts, how much of each miss does the weather
explain, and how often do the official numbers change after publication?

These pages describe every table behind the answers: its columns, its tests and where its
data comes from. They are rebuilt after each scheduled load that passes all tests.

### Start here

| Table | One row is |
|---|---|
| [fct_forecast_error](#!/model/model.gridtruth.fct_forecast_error) | One operator and hour: demand, forecast, and the miss split into weather and unexplained |
| [fct_forecast_error_corrected](#!/model/model.gridtruth.fct_forecast_error_corrected) | The same hour with confirmed reporting faults put right |
| [agg_timing_check](#!/model/model.gridtruth.agg_timing_check) | One operator and month: whether the forecast sits an hour early or late |
| [fct_revision](#!/model/model.gridtruth.fct_revision) | One change to a number after it was first captured |
| [agg_ba_daily](#!/model/model.gridtruth.agg_ba_daily) | One operator and local day |
| [agg_country_daily](#!/model/model.gridtruth.agg_country_daily) | One country and day: the national day-ahead energy miss, for India and the US |
| [agg_weather_explained](#!/model/model.gridtruth.agg_weather_explained) | One operator and year: share of the miss that temperature explains |
| [dim_ba](#!/model/model.gridtruth.dim_ba) | One grid operator per status, and whether it can be ranked fairly |

### How to read the numbers

- **Error** is actual demand minus the day-ahead forecast. Above zero, the forecast was too low.
- **To combine days or operators**, add up the MWh first and divide once. Averaging the
  ratios gives a wrong answer.
- **Rank only** operators whose `ranking_group` is `ranked`. For the others, forecast and
  demand may not cover the same thing.
- **Times:** `period_utc` marks the end of the hour.

To see how the tables connect, use the round button at the bottom right.

[Code, method and decisions](https://github.com/Skpkush/gridtruth). Data: US Energy Information
Administration, Form EIA-930, Grid Controller of India, and [Open-Meteo](https://open-meteo.com/) (CC BY 4.0). Not
affiliated with EIA or Grid-India.
{% enddocs %}
