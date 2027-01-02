# GridTruth

How wrong are US power-grid demand forecasts, how much of each miss does the
weather explain, and how often do the official numbers change after publication?

## The finding

The published US forecast miss rose from 3.3% of demand in 2024 to 4.0% in 2026. **Forecasting
barely changed. The published numbers got worse.** With known reporting faults put right, the miss goes
from 3.1% to 3.2%.

![Published forecast miss by month, as published and with known reporting faults put right](docs/images/national-miss.png)

| Fault | Status |
|---|---|
| **California** counts battery charging in demand but not in the forecast, and its demand was published an hour late until 2 December 2025. Its 2026 miss is 2.8%, not 9.4% | Confirmed against the operator's own data |
| **Southwest Power Pool's** forecast jumped about 12% on 7 May 2025 while demand did not | Step found here. Compared with the operator's own forecast by [grid-forecast-audit](https://github.com/jinnn11/grid-forecast-audit) |
| **PJM's** forecast looks an hour early in every year. Moved by an hour, its miss falls from 3.5% to 2.5% in 2026 | Likely, not confirmed, not corrected |
| **Associated Electric's** forecast looks an hour late since 1 September 2026 | Likely, not confirmed, not corrected |

A wrong temperature forecast explains little: 1.8% of the error's variance at a typical operator.

grid-forecast-audit published the California and Southwest Power Pool faults first. This project
checked California again from the source, corrected one of its dates, and added a monthly check that
looks for hour shifts at every operator. [Evidence for each fault](docs/decisions/005-reporting-faults.md).

## India and the US

India's day-ahead forecasts miss the day's electricity by 1.9% on average. The US total misses by 0.7%, but only
because dozens of separate misses cancel out. Taken one at a time, the largest US operators do no better than India.

![Average daily miss on the same 1,121 days: US total 0.7%, ERCOT 1.6%, PJM 1.9%, India 1.9%, MISO 2.4%](docs/images/india-us.png)

India publishes its error but not the forecast, so nobody outside can check it. [Method and limits](docs/decisions/006-india.md).

**[Open the live page](https://gridtruth-dgvnkxa6eb7uynoafrti7m.streamlit.app/)** · [Case study](docs/case-study.md) · [Findings and queries](docs/findings.md) · [Model documentation](https://skpkush.github.io/gridtruth/)

If the page is asleep, press the button on it and wait about half a minute.

## Watch the demo

This 72-second video follows one fault from the headline down to the raw rows for one day. It was
recorded before the faults were corrected, so its headline leaves the two operators out instead.
It has no sound. You can also [download it at full size](docs/video/gridtruth-demo.mp4?raw=true).

![Demo video: from the national miss, to Southwest Power Pool's forecast jump on 7 May 2025, to the raw rows](docs/video/gridtruth-demo.gif)

## How collection works

GitHub Actions pulls each source four times a day and saves it as Parquet with its
load time. Files are never overwritten, so any past view can be rebuilt.

| Load (UTC) | Grid data re-pulled | Why |
|---|---|---|
| 20:47, 03:47 | Last 3 days | To catch first-published demand before EIA's 7:00 a.m. Eastern next-day collection |
| 09:17 | Last 3 days | To catch that day's corrections |
| 17:17 | Last 35 days | To catch later corrections |

| File | One row is | Source |
|---|---|---|
| `raw_eia_region` | One region or operator, hour and series: demand (`D`), day-ahead forecast (`DF`), net generation (`NG`) | EIA-930 |
| `raw_eia_fuel` | One region or operator, hour and fuel | EIA-930 |
| `raw_weather` | One city and hour: temperature, and the value predicted 24 hours earlier | Open-Meteo Previous Runs |

| `raw_india_forecast_error`, `raw_india_power_supply` | One daily report: India's own forecast error, or its energy and shortage | Grid-India, once a week |

- Files are attached to a monthly release (`raw-YYYY-MM`).
- These are the scheduled times. GitHub started the first runs 4.7 to 7.5 hours late, so the
  schedule allows for that. The first two only save files.
- Each load, and how late it started, is logged on the [`load-log`](https://github.com/Skpkush/gridtruth/tree/load-log) branch.
- If one source fails, the others are still saved and the run is marked failed.

## History

The `history` workflow loads January 2022 onward from the same EIA API, one file
per source per month, into the `raw-history` release.

EIA's six-month bulk files are a cross-check only:
`python -m ingestion.backfill --from-year 2022` downloads them to `data/backfill/`.
[Decision 001](docs/decisions/001-history-source.md) explains why they are not the main source.

India's reports were loaded once in full, from the file list as it was on 28 December 2026. The `india` workflow
then fetches the last 120 days again every week, because Grid-India can publish weeks late.

## Warehouse

`python -m ingestion.load <folder>` uploads Parquet files to Databricks and appends
them to the tables in `workspace.raw`. It is safe to repeat: each file loads once.

dbt builds these on top:

| Model | One row is |
|---|---|
| `int_demand_versions` | One distinct value per operator, hour and series, with when it was first seen and replaced |
| `fct_demand_hourly` | One operator and hour, latest values, with bad values labelled |
| `fct_forecast_error` | One operator and hour where demand and forecast are both usable, split into weather and unexplained |
| `fct_forecast_error_corrected` | The same, with the confirmed faults in `seed_reporting_fault` put right |
| `agg_timing_check` | One operator and month: whether the forecast lines up with demand or sits an hour early or late |
| `agg_weather_explained` | One operator and year: share of the error the temperature miss explains |
| `fct_revision` | One change to a published value |
| `fct_india_daily` | One day in India: the published forecast error, energy and shortage |
| `agg_country_daily` | One country and day: the national day-ahead energy miss, for India and the US |
| `agg_ba_daily` | One operator and local day, for Power BI |
| `dim_ba`, `dim_date`, `dim_hour`, `dim_fuel` | One member; `dim_ba` has one row per operator status |

The scheduled GitHub job loads new files and publishes to `workspace.analytics`. Local
runs go to `analytics_dev`. Every pull request builds and tests all models on the last
45 days in `analytics_ci`.

Decisions: [history source](docs/decisions/001-history-source.md),
[append-only raw data](docs/decisions/002-append-only-raw.md),
[excluded operators](docs/decisions/003-excluded-operators.md),
[weather model](docs/decisions/004-weather-model.md),
[reporting faults](docs/decisions/005-reporting-faults.md),
[India](docs/decisions/006-india.md). Every metric is defined once, in [metric definitions](docs/metrics.md).

## Power BI report

![Overview page: a 4.0% published miss over 12 months and 3.2% with faults put right, the monthly trend of both, the worst five operators and the ones left out](docs/images/powerbi-overview.png)

![BA scorecard page filtered to Southwest Power Pool in 2026: a 9.7% miss, with the forecast too high in every month](docs/images/powerbi-scorecard.png)

The other two pages show [what the weather explains](docs/images/powerbi-weather.png) and
[how often published numbers change](docs/images/powerbi-data-trust.png). Overview image taken on 28 December 2026, the others a day earlier.

`powerbi/GridTruth.pbip` holds the report as text: seven tables, 22 measures and four pages
(Overview, BA scorecard, Why it missed, Data trust). To open it with your own data, set
`Databricks_Host`, `Databricks_HTTP_Path` and `Databricks_Schema` under Transform data >
Edit parameters, then refresh and sign in with OAuth. Rankings use only operators whose
`Ranking group` is `ranked`.

## Web page

[The live page](https://gridtruth-dgvnkxa6eb7uynoafrti7m.streamlit.app/) (`app/streamlit_app.py`) shows the same figures for anyone with a browser. It never talks to
Databricks, so it works while the warehouse is paused. After every tested build, the
scheduled job exports eight small Parquet files to the `web-data` branch, and the page checks
for new ones every hour. If a download fails, it keeps showing the last good one.

To run it on published data: `pip install -r app/requirements.txt`, then
`streamlit run app/streamlit_app.py`. To use your own export instead, with the `DBT_*`
settings from [Set up](#set-up):

```
pip install -r requirements-dbt.txt -r app/requirements.txt
python -m app.export --schema analytics
streamlit run app/streamlit_app.py
```

## Model documentation

The scheduled job also builds the dbt docs site: every table, column, test and how they connect.
It is published at <https://skpkush.github.io/gridtruth/> while the repository variable
`PUBLISH_DOCS` is `true`. A fork must also set GitHub Pages to deploy from GitHub Actions.

## Known limits

- EIA `period` is in UTC and marks the **end** of the hour.
- Values are stored as the text EIA sent. Typing and cleaning happen in dbt.
- MISO and LG&E (`LGEE`) report on UTC-5 all year, so they have no 23 or 25-hour days. EIA lists them as Eastern.
- `temperature_2m` is the weather model's latest value, not a station reading.
- Weather uses the GFS model because its history reaches back to January 2022.
- Weather covers 110 cities, weighted by population for each operator. The choice of cities is our judgement.

## Set up

1. Get a free key at <https://www.eia.gov/opendata/register.php>.
2. Store it in the repository; the command prompts for the value: `gh secret set EIA_API_KEY`
3. Start the first load: `gh workflow run collect.yml`

To run locally, set `EIA_API_KEY` in your shell, then:

```
pip install -r requirements-dev.txt
pytest
python -m ingestion.run --days 3
```

To use Databricks, install its CLI and sign in with
`databricks auth login --profile gridtruth`. Then, in PowerShell:

```powershell
pip install -r requirements-dbt.txt
$env:DATABRICKS_CONFIG_PROFILE = "gridtruth"
python -m ingestion.load --create data/raw

$env:DBT_HOST = "<workspace>.cloud.databricks.com"
$env:DBT_HTTP_PATH = "/sql/1.0/warehouses/<warehouse id>"
$env:DBT_ACCESS_TOKEN = (databricks auth token --profile gridtruth | ConvertFrom-Json).access_token
cd dbt
dbt deps
dbt build
```

The access token is short-lived. Run that line again if dbt reports an expired token.

Portfolio project, non-commercial. Data: U.S. Energy Information Administration,
Grid Controller of India, and [Open-Meteo](https://open-meteo.com/) (CC BY 4.0).
