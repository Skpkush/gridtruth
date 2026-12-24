"""Load EIA-930 history from EIA's six-month bulk files, one Parquet file each.

    python -m ingestion.backfill --from-year 2022

Every column is kept as the text EIA published, including its imputed and
adjusted values. History holds only today's version of each number: earlier
revisions were never published, so they cannot be recovered.
"""

import argparse
import csv
import gzip
import io
import re
import sys
import time
import zlib
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

import pyarrow as pa
import pyarrow.csv as pc
import pyarrow.parquet as pq
import requests
from urllib3.exceptions import HTTPError

from ingestion.http import SourceError

BASE_URL = "https://www.eia.gov/electricity/gridmonitor/sixMonthFiles"
KEYS = ("balancing_authority", "utc_time_at_end_of_hour")
REQUIRED = KEYS + ("data_date", "hour_number", "demand_mw", "demand_forecast_mw", "demand_mw_adjusted")


def half_years(from_year, today):
    for year in range(from_year, today.year + 1):
        yield f"{year}_Jan_Jun"
        if year < today.year or today.month > 6:
            yield f"{year}_Jul_Dec"


def column_name(text):
    return re.sub(r"[^a-z0-9]+", "_", text.lower()).strip("_")


def download(url, *, attempts=4, sleep=time.sleep):
    """Return (csv bytes, Last-Modified). Rejects cut-off files, which still parse as CSV."""
    reason = "no attempt made"
    for attempt in range(attempts):
        if attempt:
            sleep(2**attempt)
        try:
            with requests.get(
                url, headers={"Accept-Encoding": "gzip"}, stream=True, timeout=60
            ) as response:
                if response.status_code != 200:
                    reason = f"HTTP {response.status_code}"
                    continue
                body = response.raw.read(decode_content=False)
                headers = response.headers
        except (requests.RequestException, HTTPError, OSError) as exc:
            reason = type(exc).__name__
            continue
        expected = headers.get("Content-Length")
        if expected and len(body) != int(expected):
            reason = f"cut off at {len(body)} of {expected} bytes"
            continue
        if headers.get("Content-Encoding") == "gzip":
            try:
                body = gzip.decompress(body)
            except (EOFError, OSError, zlib.error):
                reason = "damaged gzip data"
                continue
        return body, headers.get("Last-Modified")
    raise SourceError(f"{url}: {reason}")


def parse(body):
    """Read the CSV with every column as text and tidy column names."""
    header = body[: body.index(b"\n")].decode("utf-8-sig")
    names = next(csv.reader([header.strip()]))
    clean = [column_name(n) for n in names]
    if len(set(clean)) != len(clean):
        raise SourceError("two columns have the same name after tidying")
    if missing := set(REQUIRED) - set(clean):
        raise SourceError(f"missing columns: {sorted(missing)}")
    table = pc.read_csv(
        io.BytesIO(body),
        read_options=pc.ReadOptions(column_names=clean, skip_rows=1),
        convert_options=pc.ConvertOptions(
            column_types={n: pa.string() for n in clean}, strings_can_be_null=True, null_values=[""]
        ),
    )
    if not table.num_rows:
        raise SourceError("file has no rows")
    return table


def load(period, loaded_at, out_dir):
    path = out_dir / f"raw_eia_bulk_{period}_{loaded_at:%Y%m%dT%H%M%SZ}.parquet"
    body, modified = download(f"{BASE_URL}/EIA930_BALANCE_{period}.csv")
    table = parse(body)
    n = table.num_rows
    table = (
        table.append_column("source_file", pa.array([f"EIA930_BALANCE_{period}.csv"] * n))
        .append_column("source_modified", pa.array([modified] * n, pa.string()))
        .append_column("ingested_at", pa.array([loaded_at] * n, pa.timestamp("us", tz="UTC")))
    )
    temporary = path.with_suffix(".tmp")
    pq.write_table(table, temporary, compression="zstd")
    temporary.rename(path)
    return path, n


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--from-year", type=int, default=2022)
    parser.add_argument("--out", type=Path, default=Path("data/backfill"))
    args = parser.parse_args(argv)
    args.out.mkdir(parents=True, exist_ok=True)
    loaded_at = datetime.now(timezone.utc).replace(microsecond=0)

    def attempt(period):
        try:
            return period, load(period, loaded_at, args.out), None
        except SourceError as exc:
            return period, None, exc

    failed = False
    with ThreadPoolExecutor(4) as pool:
        for period, saved, error in pool.map(attempt, half_years(args.from_year, loaded_at)):
            if error:
                failed = True
                print(f"FAILED {period}: {error}", file=sys.stderr)
            else:
                path, rows = saved
                print(f"saved {path} ({rows:,} rows, {path.stat().st_size / 1e6:.1f} MB)")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
