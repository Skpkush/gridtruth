# The US grid forecast error is rising, but two operators explain almost all of it

Every day, US grid operators predict how much electricity people will use tomorrow. The predictions and the actual demand are both public. I wanted to know which operator misses most, and whether the weather is to blame.

The simple answer looked clear. In 2024 the published forecasts missed by 3.3% of demand. In 2026 they missed by 4.0%. Forecasting seemed to be getting worse.

It mostly isn't. Take out two operators, Southwest Power Pool (SPP) and California, and the miss has stayed at 3.2% for three years.

![Published forecast miss by month, with and without SPP and California](images/national-miss.png)

## SPP: the forecast changed overnight

SPP runs the grid across a large part of the central US. Until May 2025 its misses went both ways, which is what you expect from a forecast.

On 7 May 2025 that changed. In the hour ending 20:00 UTC, demand was 31,301 MWh, almost the same as the day before. The forecast for that hour went from 30,889 to 35,123 MWh.

It has stayed high since. In the four weeks before, the forecast was too high in 45% of hours. In the four weeks after, it was too high in 88%.

People did not start using electricity differently that morning, and a forecasting team does not get this much worse overnight. The likely explanation is that SPP began reporting a different forecast. I found no public notice that confirms it.

## California: the batteries

California's miss grew more slowly, from 3.6% in 2022 to 9.4% in 2026, and it sits in the middle of the day.

That is when its batteries charge. The Energy Information Administration (EIA) allows an operator that cannot separate battery charging to report it inside demand. If the forecast leaves charging out, the two numbers stop measuring the same thing.

I tested this with the fuel data. California's batteries appear under "Other", which goes below zero when they charge. In 2026 the hourly miss and the hourly charging move almost together, with a correlation of 0.96.

![California's average miss and battery charging by hour of day in 2026](images/california-batteries.png)

Subtract the charging from demand and California's miss falls from 9.4% to 2.8%. On that basis it would rank in the better third of operators.

## Is the weather to blame?

Not much, at least in a way I can measure.

I compared the temperature predicted 24 hours earlier with the later value, for 110 cities matched to operators. Then I fitted the forecast error against that temperature miss, by operator and season. Each year was scored using only earlier years, so the model could not learn from its own answers.

For a typical operator, a wrong temperature forecast explains 1.8% of the variation in the error. The highest is the Tennessee Valley Authority, at 10.5%.

This does not mean weather is unimportant. I used one global weather model, and I did not test humidity, wind or cloud.

## So who misses most?

I would not name a worst operator from the published numbers alone. Florida Municipal Power Pool has the largest miss of the last 12 months, at 18.4%. It had been near 4% for years, then sat near 29% from February to July 2026, always in one direction, and was back near 4% by September. That also looks like reporting.

This was the most useful lesson of the project. When a miss always goes the same way, check what is being counted before you judge the forecast.

## How it works

GitHub Actions collects the data several times a day and saves every load. Nothing is overwritten, because EIA changes numbers after publishing them and does not keep the old ones.

The files go into Databricks, where dbt builds the tables and runs 162 checks. Every change to the code has to pass them before it is accepted. Power BI and [a small web page](https://gridtruth-dgvnkxa6eb7uynoafrti7m.streamlit.app/) show the results.

The raw tables hold about 28 million hourly grid records. That includes repeats, since each load collects recent days again.

I also track how often a published number changes later. That record began on 22 December 2026, so it is too early to quote a rate.

## What I would check next

I would ask SPP what changed on 7 May 2025, and ask California whether its published forecast includes battery charging. Both are short questions, and the answers would show whether my explanation is right.

Every finding here can be reproduced from [one saved query each](findings.md).

Sources: [EIA, Form EIA-930](https://www.eia.gov/electricity/930-content/about.html), [EIA-930 instructions](https://catalystcoop-pudl.readthedocs.io/en/nightly/_downloads/2297feef7fae5877a95f4a67bdc3cab2/eia930_instructions_2026-07-31.pdf) (copy kept by Catalyst Cooperative) and [Open-Meteo](https://open-meteo.com/) (CC BY 4.0). Data to 23 December 2026. Not affiliated with EIA or any operator.
