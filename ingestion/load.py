"""Upload raw Parquet files to Databricks and append them to the raw tables.

    python -m ingestion.load --create data/raw data/history

Safe to repeat: files already uploaded are skipped, and COPY INTO loads each
file once. Uses the standard Databricks settings, for example
DATABRICKS_CONFIG_PROFILE locally or DATABRICKS_HOST and credentials in CI.
"""

import argparse
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from ingestion import databricks_auth

SCHEMA = "workspace.raw"
VOLUME = "/Volumes/workspace/raw/landing"

EIA = "period STRING, respondent STRING, respondent_name STRING, {series} STRING, type_name STRING, value STRING, value_units STRING"
INDIA = "title STRING, listed_on STRING, file_path STRING, file_sha256 STRING, problem STRING"
COLUMNS = {
    "raw_eia_region": EIA.format(series="type"),
    "raw_eia_fuel": EIA.format(series="fueltype"),
    "raw_weather": "period STRING, location_id STRING, model STRING, temperature_2m DOUBLE, temperature_2m_previous_day1 DOUBLE",
    "raw_india_forecast_error": "report_date STRING, demand_label STRING, demand_day_ahead STRING, demand_real_time STRING, energy_day_ahead STRING, energy_real_time STRING, " + INDIA,
    "raw_india_power_supply": "report_date STRING, energy_met_mu STRING, energy_shortage_mu STRING, max_demand_met_mw STRING, " + INDIA,
}


def table_for(filename):
    for table in COLUMNS:
        if filename.startswith(table + "_"):
            return table
    raise ValueError(f"no raw table for {filename}")


def create_statements():
    yield f"CREATE SCHEMA IF NOT EXISTS {SCHEMA}"
    yield f"CREATE VOLUME IF NOT EXISTS {SCHEMA}.landing"
    for table, columns in COLUMNS.items():
        yield (
            f"CREATE TABLE IF NOT EXISTS {SCHEMA}.{table} "
            f"({columns}, ingested_at TIMESTAMP, source_file STRING) "
            # Databricks refuses updates and deletes on this table.
            "TBLPROPERTIES ('delta.appendOnly' = 'true')"
        )


def copy_statement(table):
    names = [c.split()[0] for c in COLUMNS[table].split(", ")] + ["ingested_at"]
    return (
        f"COPY INTO {SCHEMA}.{table} FROM ("
        f"SELECT {', '.join(names)}, _metadata.file_name AS source_file "
        f"FROM '{VOLUME}/{table}/') FILEFORMAT = PARQUET"
    )


class Warehouse:
    def __init__(self, client):
        self.client = client
        self.id = next(iter(client.warehouses.list())).id

    def run(self, sql):
        from databricks.sdk.service.sql import StatementState as State

        api = self.client.statement_execution
        result = api.execute_statement(sql, self.id, wait_timeout="50s")
        while result.status.state in (State.PENDING, State.RUNNING):
            time.sleep(3)
            result = api.get_statement(result.statement_id)
        if result.status.state != State.SUCCEEDED:
            error = result.status.error
            raise RuntimeError(error.message if error else str(result.status.state))
        return result.result.data_array or [] if result.result else []


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("folders", nargs="+", type=Path)
    parser.add_argument("--create", action="store_true", help="first create any missing tables")
    args = parser.parse_args(argv)

    files = sorted(f for folder in args.folders for f in folder.glob("*.parquet"))
    if not files:
        parser.error("no Parquet files found")
    by_table = {}
    for file in files:
        by_table.setdefault(table_for(file.name), []).append(file)

    client = databricks_auth.client()
    warehouse = Warehouse(client)
    if args.create:  # the scheduled job's login may add rows but not create raw tables
        for statement in create_statements():
            warehouse.run(statement)

    for table, paths in by_table.items():
        folder = f"{VOLUME}/{table}"
        client.files.create_directory(folder)
        present = {f.name: f.file_size for f in client.files.list_directory_contents(folder)}
        # A different size means an earlier upload was cut off, so send it again.
        waiting = [p for p in paths if present.get(p.name) != p.stat().st_size]

        def upload(path):
            with open(path, "rb") as handle:
                client.files.upload(f"{folder}/{path.name}", handle, overwrite=True)

        with ThreadPoolExecutor(6) as pool:
            list(pool.map(upload, waiting))
        warehouse.run(copy_statement(table))
        rows = warehouse.run(f"SELECT count(*), count(DISTINCT source_file) FROM {SCHEMA}.{table}")
        print(f"{table}: uploaded {len(waiting)} files; table has {rows[0][0]} rows from {rows[0][1]} files")
    return 0


if __name__ == "__main__":
    sys.exit(main())
