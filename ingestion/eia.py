"""EIA-930 hourly grid data from the EIA v2 API, one row per value as received."""

import sys
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import timedelta

from ingestion.http import SourceError, get_json

BASE_URL = "https://api.eia.gov/v2/electricity/rto"
MAX_ROWS = 5000
HOUR = "%Y-%m-%dT%H"


@dataclass(frozen=True)
class Dataset:
    route: str
    series_field: str
    chunk_hours: int  # small enough that a chunk normally fits in one page
    series: tuple = ()  # empty means all


REGION = Dataset("region-data", "type", 12, ("D", "DF", "NG"))
FUEL = Dataset("fuel-type-data", "fueltype", 8)


def windows(start, end, hours):
    """Split an inclusive hour range into inclusive, non-overlapping chunks."""
    while start <= end:
        stop = min(start + timedelta(hours=hours - 1), end)
        yield start, stop
        start = stop + timedelta(hours=1)


def fetch_window(dataset, start, end, api_key, get=get_json):
    params = {
        "api_key": api_key,
        "frequency": "hourly",
        "data[0]": "value",
        "start": start.strftime(HOUR),
        "end": end.strftime(HOUR),
        "length": MAX_ROWS,
        # A total order, so paging cannot skip or repeat rows.
        "sort[0][column]": "period",
        "sort[0][direction]": "asc",
        "sort[1][column]": "respondent",
        "sort[1][direction]": "asc",
        "sort[2][column]": dataset.series_field,
        "sort[2][direction]": "asc",
    }
    if dataset.series:
        params[f"facets[{dataset.series_field}][]"] = list(dataset.series)

    rows = []
    while True:
        payload = get(f"{BASE_URL}/{dataset.route}/data/", {**params, "offset": len(rows)})
        try:
            page = payload["response"]["data"]
            total = int(payload["response"]["total"])
        except (KeyError, TypeError, ValueError):
            raise SourceError(f"{dataset.route}: unexpected response shape") from None
        rows.extend(page)
        if not page or len(rows) >= total:
            break

    label = f"{dataset.route} {params['start']}..{params['end']}"
    if len(rows) != total:
        raise SourceError(f"{label}: got {len(rows)} rows, source reports {total}")
    keys = {(r["period"], r["respondent"], r[dataset.series_field]) for r in rows}
    if len(keys) != len(rows):
        # Expected around daylight-saving changes. Keep what EIA sent; dbt handles it.
        print(f"WARNING {label}: {len(rows) - len(keys)} duplicate keys kept", file=sys.stderr)
    return rows


def fetch(dataset, start, end, api_key, *, workers=4, get=get_json):
    with ThreadPoolExecutor(workers) as pool:
        chunks = pool.map(
            lambda w: fetch_window(dataset, *w, api_key, get),
            windows(start, end, dataset.chunk_hours),
        )
        rows = [row for chunk in chunks for row in chunk]
    if not rows:
        raise SourceError(f"{dataset.route}: no rows returned")
    # Values stay as the text EIA sent; typing happens in dbt staging.
    return [{k.replace("-", "_"): v for k, v in row.items()} for row in rows]
