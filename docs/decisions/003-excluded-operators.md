# 003: Which operators are left out of rankings

**Status:** accepted, 24 December 2026

## Decision

Eight operators are excluded from any ranking of forecast error, because EIA names them
as systems whose forecast and demand cannot be compared meaningfully: `AVA`, `FPC`,
`GVL`, `LGEE`, `PSEI`, `SEC`, `SPA` and `TEPC`.

Their forecasts include power that is delivered elsewhere, or their demand includes
load that others control ([EIA, About the EIA-930 data](https://www.eia.gov/electricity/gridmonitor/about)).

They stay in every table, with `is_forecast_comparable` and `is_rankable` set to false.

## Not excluded, but do not rank without checking

EIA does not name these, so excluding them would be our own judgement. Their errors look
like a difference in what is being reported, not poor forecasting:

- **`SRP`** (Salt River Project): monthly error was 3 to 5% until February 2026, then
  rose to 18% in April and 51% in December, with the forecast above demand.
- **`PSCO`** (Public Service Company of Colorado): 22% error in 2026, almost all in one
  direction. Demand is consistently above the forecast.

`dim_ba.ranking_group` marks these two `check_first` and EIA's eight `not_comparable`.
Rankings use only `ranked` operators. The report lists the others separately.

## Bad values

EIA publishes hourly operator values as reported, including errors. They are labelled,
never removed: `missing`, `zero`, `negative` or `spike`. Only `ok` hours count towards
forecast error.

A spike is a value at or above 1.5 times the operator's 99.9th percentile. EIA uses 1.5
times the past maximum. One bad value breaks that rule: `BANC` once reported 3.3 million
MWh for an hour, against a normal peak near 4,500, and every later error would pass.
