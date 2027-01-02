"""Export the small Parquet files the web page reads.

    python -m app.export --schema analytics

Needs DBT_HOST, DBT_HTTP_PATH and DBT_ACCESS_TOKEN, the same settings dbt uses.
The page never talks to Databricks, so it stays up while the warehouse is paused.
"""

import argparse
import os
import re
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pyarrow.parquet as pq

FOLDER = Path(__file__).parent / "data"

# Sums, not ratios, so the page can combine days and operators and divide once at the end.
QUERIES = {
    "operators": """
        select ba_code, ba_name, region_name, ranking_group
        from {schema}.dim_ba
        where is_current
        order by ba_code""",
    "daily": """
        select ba_code, local_date, hours_compared,
            cast(compared_demand_mwh as double) as demand_mwh,
            cast(error_mwh as double) as error_mwh,
            cast(absolute_error_mwh as double) as absolute_error_mwh,
            hours_tracked, hours_revised,
            cast(corrected_demand_mwh as double) as corrected_demand_mwh,
            cast(corrected_error_mwh as double) as corrected_error_mwh,
            cast(corrected_absolute_error_mwh as double) as corrected_absolute_error_mwh
        from {schema}.agg_ba_daily
        order by ba_code, local_date""",
    # The same hours with known reporting faults put right, only for operators where one was.
    "corrected_hour_of_day": """
        select ba_code, cast(year(local_date) as int) as year, cast(local_hour as int) as local_hour,
            cast(sum(demand_mwh) as double) as demand_mwh,
            cast(sum(error_mwh) as double) as error_mwh,
            cast(sum(absolute_error_mwh) as double) as absolute_error_mwh
        from {schema}.fct_forecast_error_corrected
        where ba_code in (select ba_code from {schema}.seed_reporting_fault where is_applied)
        group by all
        order by ba_code, year, local_hour""",
    "faults": """
        select ba_code, series, fix, evidence, is_applied, first_hour_utc, last_hour_utc, note
        from {schema}.seed_reporting_fault
        order by ba_code, first_hour_utc""",
    "hour_of_day": """
        select ba_code, cast(year(local_date) as int) as year, cast(local_hour as int) as local_hour,
            cast(sum(demand_mwh) as double) as demand_mwh,
            cast(sum(error_mwh) as double) as error_mwh,
            cast(sum(absolute_error_mwh) as double) as absolute_error_mwh
        from {schema}.fct_forecast_error
        group by all
        order by ba_code, year, local_hour""",
    "recent": """
        select ba_code, period_utc, cast(demand_mwh as double) as demand_mwh,
            cast(forecast_mwh as double) as forecast_mwh
        from {schema}.fct_forecast_error
        where local_date > (select max(local_date) from {schema}.fct_forecast_error) - interval 10 days
        order by ba_code, period_utc""",
    # Variances do not add up, so the share is worked out here, over all scored years.
    "weather": """
        select ba_code, cast(count(*) as int) as hours_scored,
            cast(1 - try_divide(var_pop(unexplained_error_mwh), var_pop(error_mwh)) as double) as explained_share
        from {schema}.fct_forecast_error
        where weather_error_mwh is not null
        group by ba_code
        order by ba_code""",
    "countries": """
        select country_code, local_date, energy_mwh, energy_error_share, corrected_error_share,
            shortage_share, holiday_name, is_complete
        from {schema}.agg_country_daily
        where local_date >= date '2023-10-01'
        order by country_code, local_date""",
}


def check_schema(schema):
    if not re.fullmatch(r"[a-z_]+(\.[a-z_]+)?", schema):
        raise ValueError(f"unexpected schema name: {schema}")


def export(schema, folder=FOLDER, check=False):
    check_schema(schema)
    from databricks import sql

    def run(item):
        name, query = item
        with sql.connect(
            server_hostname=os.environ["DBT_HOST"],
            http_path=os.environ["DBT_HTTP_PATH"],
            access_token=os.environ["DBT_ACCESS_TOKEN"],
        ) as connection, connection.cursor() as cursor:
            cursor.execute(query.format(schema=schema))
            return name, cursor.fetchall_arrow()

    with ThreadPoolExecutor(len(QUERIES)) as pool:
        tables = dict(pool.map(run, QUERIES.items()))
    if check:
        print(f"all {len(tables)} queries work")
        return
    # Write only after every query worked, so files never mix two exports.
    empty = [name for name, table in tables.items() if table.num_rows == 0]
    if empty:
        raise RuntimeError(f"no rows for {', '.join(empty)}")
    folder.mkdir(parents=True, exist_ok=True)
    for name, table in tables.items():
        path = folder / f"{name}.parquet"
        pq.write_table(table, path, compression="zstd")
        print(f"{name}: {table.num_rows:,} rows, {path.stat().st_size / 1e6:.2f} MB")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--schema", default="analytics")
    parser.add_argument("--check", action="store_true", help="run the queries without writing files")
    args = parser.parse_args()
    export(args.schema, check=args.check)
