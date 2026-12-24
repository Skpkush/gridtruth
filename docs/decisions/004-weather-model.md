# 004: How much of a forecast miss the weather explains

**Status:** accepted, 24 December 2026

## Method

1. For each operator and hour, take the temperature minus the temperature predicted 24
   hours earlier, averaged over the operator's cities by 2025 metro population.
2. Split the miss at 18 °C into a cooling part and a heating part.
3. For each operator and season, fit forecast error on both parts by least squares.
4. Score each year with slopes from earlier years only: 2022 trains 2023, and so on.
5. Explained share = 1 − (unexplained variance ÷ total error variance).

A slope needs 200 hours with a miss, or it is set to zero. These rules were fixed before
any score was seen. A unit test checks that a year cannot influence its own slopes.

## Result

On hours the model had not seen, 2023 to 2026, the temperature miss explains very little.
Across the 45 comparable operators the median was 1.8%, and 1.2% to 2.1% in single years. The highest
operators over the whole period were TVA (10.5%), CHPD (9.7%) and ERCO (8.8%). Thirteen
scored below zero, which means the slopes did not carry over to later years.

The Power BI report shows 43 operators, because it also leaves out `SRP` and `PSCO` (decision 003).
Its median is also 1.8%, and 1.2% to 2.6% in single years.

## Checks that it is not a mistake

- The error matches the temperature miss best at the same hour, not a shifted one.
- Summer demand follows the mapped temperatures closely (median correlation 0.87).
- Fitted and scored on the same hours, the typical share is still only 2 to 3%.

## What it does not show

- It does not show that weather is unimportant to forecasting, only that our measure of
  the temperature surprise explains little of the published error.
- Operators use their own weather forecasts. Ours is one global model (GFS), and both
  temperatures come from that model, not from stations.
- Forecasts for a whole day are made at one time, so many hours were predicted more than
  24 hours ahead. Humidity, wind and cloud are not included.
- The unexplained part is not proof of data-centre load. It also holds model error,
  rooftop solar, outages and bad data.

## City map

`seed_ba_city` lists up to nine cities per operator. The choice is our judgement.
`BPAT` leaves out Seattle, which has its own operators. `WALC` and `SWPW` cover scattered
areas, so their results are less certain.

## Gaps

Open-Meteo has no 24-hour-earlier temperature for about three weeks from the end of
December 2023. Those hours have no weather split. Operators new to the data have none
until their second calendar year.
