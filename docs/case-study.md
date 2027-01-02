# US grid forecasts are not getting worse. The published numbers are

Every day, US grid operators predict how much electricity people will use tomorrow. The predictions and the actual demand are both public. I wanted to know which operator misses most, and whether the weather is to blame.

The simple answer looked clear. In 2024 the published forecasts missed by 3.3% of demand. In 2026 they missed by 4.0%. Forecasting seemed to be getting worse.

It isn't. Some of the published numbers do not measure what they seem to. Put the known faults right, and the miss goes from 3.1% to 3.2%.

![Published forecast miss by month, as published and with known reporting faults put right](images/national-miss.png)

## California: two faults at once

California's published miss grew from 3.6% in 2022 to 9.4% in 2026, and it sits in the middle of the day. That is when its batteries charge.

I downloaded the operator's own hourly load, day-ahead forecast and battery output, and compared them with the numbers published by the Energy Information Administration (EIA).

The forecast matched exactly in all 8,075 hours I sampled. The demand did not. From June 2022 to 2 December 2025 it was one hour late.

The second fault is about counting. The demand includes batteries charging, and the forecast leaves them out. In 2026 the hourly miss and the hourly charging move almost together, with a correlation of 0.96.

![California's average miss and battery charging by hour of day in 2026](images/california-batteries.png)

With both put right, California's miss stays between 2.2% and 2.8% in every year. It is one of the better forecasts in the country.

## SPP: the forecast changed overnight

Southwest Power Pool (SPP) runs the grid across a large part of the central US. Until May 2025 its misses were small.

On 7 May 2025 that changed, in the first hour of the day. The published forecast rose by about 12% while demand stayed level. In the four weeks before, the forecast was too high in 45% of hours. In the four weeks after, it was too high in 88%.

A forecasting team does not get this much worse overnight. Another project, [grid-forecast-audit](https://github.com/jinnn11/grid-forecast-audit), compared the published numbers with SPP's own forecast for 2025. They matched closely until 6 May and stopped matching on 7 May. SPP's own forecast did not get worse.

I could not reach SPP's server to repeat that check. So I leave SPP out of the corrected figure from that day, instead of guessing a fix.

## Two more that look wrong

Once I knew an hour could slip, I wrote a check that looks for it at every operator, every month. It found California without being told. It also found two others.

- **PJM**, the largest US operator. Its forecast rises and falls about an hour before demand does, in every year since 2022. PJM publishes the hours of its five highest summer peaks, and demand agrees with 24 of those 25. So the demand looks right and the forecast looks an hour early. Moved by an hour, the 2026 miss falls from 3.5% to 2.5%.
- **Associated Electric**, in the central US. Its forecast has looked an hour late since 1 September 2026. Moved back, its miss falls from 3.5% to 1.2%.

Neither operator has confirmed this, so I have not corrected them. The check now runs with every update and warns when a new one appears.

## Who found it first

grid-forecast-audit published the California and SPP faults in November 2026. I had reached a weaker version of the same finding separately, and called the causes likely. Their work showed me how to test them.

Checking for myself was still useful. That project moved California's battery figures back by an hour for the whole late period, and said it had checked this directly only for 2025. The operator's data shows they were on time until 31 October 2023. The later date brings California's corrected 2023 miss down from 2.5% to 2.3%.

## Is the weather to blame?

Not much, at least in a way I can measure.

I compared the temperature predicted 24 hours earlier with the later value, for 110 cities matched to operators. Then I fitted the forecast error against that temperature miss, by operator and season. Each year was scored using only earlier years, so the model could not learn from its own answers.

For a typical operator, a wrong temperature forecast explains 1.8% of the variation in the error. The highest is the Tennessee Valley Authority, at 10.5%.

This does not mean weather is unimportant. I used one global weather model, and I did not test humidity, wind or cloud.

## How does India compare?

India's grid operator, Grid-India, has published its own day-ahead error since October 2023. It gives one figure for the whole country each day. I read all 1,130 reports and compared the same 1,121 days in both countries.

At first the US looks far better. Its national total misses the day's electricity by 0.7% on average, and India's by 1.9%.

That comparison flatters the US. Its total adds up dozens of operators, and when one guesses too high while another guesses too low, the misses cancel. So I measured the three largest US operators one at a time. They miss by 1.6% to 2.4%, and India sits in the middle.

![Average daily miss: US total 0.7%, ERCOT 1.6%, PJM 1.9%, India 1.9%, MISO 2.4%](images/india-us.png)

Neither country has improved over the last two years. Both do worse on national holidays.

There is one thing I cannot check. India publishes its error but not the forecast behind it, so it is marking its own work.

## So who misses most?

I would not name a worst operator from the published numbers alone. Florida Municipal Power Pool has the largest miss of the last 12 months, at 18.4%. It had been near 4% for years, then sat near 29% from February to July 2026, always in one direction, and was back near 4% by September. That also looks like reporting, though I have not checked it.

This was the most useful lesson of the project. When a miss always goes the same way, check what is being counted before you judge the forecast.

## How it works

GitHub Actions collects the data several times a day and saves every load. Nothing is overwritten, because EIA changes numbers after publishing them and does not keep the old ones.

The files go into Databricks, where dbt builds the tables and runs 196 checks. Every change to the code has to pass them before it is accepted. Power BI and [a small web page](https://gridtruth-dgvnkxa6eb7uynoafrti7m.streamlit.app/) show the results.

The raw tables hold about 28 million hourly grid records. That includes repeats, since each load collects recent days again.

I also track how often a published number changes later. That record began on 22 December 2026, so it is too early to quote a rate.

## What I would check next

I would ask PJM and Associated Electric which hour their forecasts are stamped with, and ask SPP what changed on 7 May 2025. All three are short questions.

Every finding here can be reproduced from [one saved query each](findings.md).

Sources: [EIA, Form EIA-930](https://www.eia.gov/electricity/930-content/about.html), [EIA-930 instructions](https://catalystcoop-pudl.readthedocs.io/en/nightly/_downloads/2297feef7fae5877a95f4a67bdc3cab2/eia930_instructions_2026-07-31.pdf) (copy kept by Catalyst Cooperative) and [Open-Meteo](https://open-meteo.com/) (CC BY 4.0), and [Grid Controller of India](https://grid-india.in/en/operations/demand-forecast-error-daily). US data to 23 December 2026, India data to 13 November 2026. Not affiliated with EIA or any operator.
