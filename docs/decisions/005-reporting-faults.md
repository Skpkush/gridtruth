# 005: Putting known reporting faults right

**Status:** accepted, 28 December 2026

## Problem

Some of the error in the published data is not forecasting error. The two numbers being compared
do not describe the same thing, or not the same hour. A chart of the published miss then shows a
trend that is not there.

## Decision

- `fct_forecast_error` stays exactly as published.
- `seed_reporting_fault` lists each known fault, the fix and the evidence.
- `fct_forecast_error_corrected` applies a fix only when it was checked against an operator's own data.
- `agg_timing_check` looks for hour shifts at every operator, every month. A dbt test warns when
  one lasts two months and is not in the list.

## The faults

| Operator | Fault | Evidence | Applied |
|---|---|---|---|
| California (`CISO`) | Demand published one hour late, 14 June 2022 to 2 December 2025, apart from one day at the start | Our comparison with the operator's own hourly load, all 60 months from January 2022 to December 2026 | Yes, moved back |
| California | "Other" fuel, which holds the batteries, one hour late from 31 October 2023 to 2 December 2025 | Our comparison with the operator's own battery output, 80 days | Yes, moved back |
| California | "Other" fuel looks one hour early before mid June 2022 | Our comparison with the operator's battery output on six days, and the timing of solar output | No, too small to matter |
| California | Demand counts battery charging, the forecast does not | Same data. EIA's charging is about 93% of the operator's | Yes, charging removed |
| Southwest Power Pool (`SWPP`) | From the first hour of 7 May 2025 the published forecast is about 12% above demand | The step is ours. The comparison with the operator's own forecast, for 2025, is by [grid-forecast-audit](https://github.com/jinnn11/grid-forecast-audit) | Yes, left out from that hour |
| PJM | Forecast looks one hour early, every year since 2022 | Pattern. Demand peaks match PJM's [published peak hours](https://www.pjm.com/-/media/DotCom/planning/res-adeq/load-forecast/summer-2025-peaks-and-5cps.pdf) on 24 of 25 days, 2022 to 2026, while the forecast peaks an hour or two sooner | No |
| Associated Electric (`AECI`) | Forecast looks one hour late since 1 September 2026 | Pattern. Moving it back cuts the miss from about 3% to about 1% | No |

## Credit

grid-forecast-audit published the California lag, the charging mismatch and the Southwest Power Pool
change in November 2026, before we checked them. Our work confirms the two California faults from
the source. We used no code from it.

One result differs. That project moved California's battery column back for the whole late period
and said it had checked this directly only for 2025. The operator's data shows the column was on
time until 31 October 2023. Using the later date lowers California's corrected 2023 miss from 2.5% to 2.3%.

## Reported

On 29 December 2026 we reported California's dates, for demand and for generation, to
[PUDL](https://github.com/catalyst-cooperative/pudl/issues/5217#issuecomment-8179399811), an open project
that publishes the same EIA data.

## Limits

- We could not reach Southwest Power Pool's own server on 28 December 2026, so we have not repeated
  that comparison, and nobody we know of has checked it for 2026.
- Leaving an operator out changes the mix. The national trend is also flat if both operators are
  left out for every year (3.28% in 2022, 3.20% in 2026).
- The timing check needs a clear daily shape. California's own fault fell below its threshold in
  some months of 2024 and 2025. A quiet result is not proof that an operator is on time.
- "Other" can hold sources besides batteries. In early 2022, when batteries were small, it matches less well.
- California's battery figures before mid June 2022 are used as published, although they look one hour
  early. Moving them leaves its corrected 2022 miss at 2.16%.
