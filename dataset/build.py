"""Build the open dataset: every tracked demand value and each time it changed.

    python -m dataset.build --schema analytics

Needs the same DBT_* settings as app/export.py. Writes to dataset/data/, which is not committed.
"""

import argparse
import os
from pathlib import Path

import pyarrow.parquet as pq

FOLDER = Path(__file__).parent / "data"

# Only hours first captured within 48 hours of ending. For older hours the first
# published value is unknown, so "no change seen" would be misleading.
QUERY = """
    select versions.ba_code, ba.ba_name, versions.period_utc, versions.version_no,
        cast(versions.value_mwh as double) as demand_mwh,
        cast(versions.previous_value_mwh as double) as previous_demand_mwh,
        cast(versions.value_mwh - versions.previous_value_mwh as double) as change_mwh,
        versions.valid_from as first_seen_at, versions.valid_to as replaced_at,
        versions.is_current
    from {schema}.int_demand_versions as versions
    inner join {schema}.fct_demand_hourly as hours
        on versions.ba_code = hours.ba_code and versions.period_utc = hours.period_utc
    inner join {schema}.dim_ba as ba on hours.ba_key = ba.ba_key
    where versions.series = 'demand' and not versions.is_region and hours.is_revision_tracked
    order by versions.ba_code, versions.period_utc, versions.version_no
"""


def build(schema):
    from databricks import sql

    from app.export import check_schema

    check_schema(schema)
    with sql.connect(
        server_hostname=os.environ["DBT_HOST"],
        http_path=os.environ["DBT_HTTP_PATH"],
        access_token=os.environ["DBT_ACCESS_TOKEN"],
    ) as connection, connection.cursor() as cursor:
        cursor.execute(QUERY.format(schema=schema))
        table = cursor.fetchall_arrow()
    if table.num_rows == 0:
        raise RuntimeError("no rows")
    FOLDER.mkdir(parents=True, exist_ok=True)
    path = FOLDER / "demand_versions.parquet"
    pq.write_table(table, path, compression="zstd")
    print(f"{path.name}: {table.num_rows:,} rows, {path.stat().st_size / 1e6:.2f} MB")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--schema", default="analytics")
    build(parser.parse_args().schema)
