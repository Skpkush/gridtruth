"""Load past hourly grid data from the EIA API, one Parquet file per month.

    python -m ingestion.history --from 2022-01 --to 2022-12

Files have the same columns as the daily pulls. Months are UTC. A month that
fails is reported and skipped, so it can be run again on its own.
"""

import argparse
import os
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

from ingestion import eia
from ingestion.http import SourceError
from ingestion.run import save

DATASETS = {"raw_eia_region": eia.REGION, "raw_eia_fuel": eia.FUEL}


def month(text):
    return datetime.strptime(text, "%Y-%m").replace(tzinfo=timezone.utc)


def months(first, last):
    """Yield the first and last hour of each month, both months included."""
    while first <= last:
        following = (first + timedelta(days=32)).replace(day=1)
        yield first, following - timedelta(hours=1)
        first = following


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--from", dest="first", type=month, required=True, metavar="YYYY-MM")
    parser.add_argument("--to", dest="last", type=month, required=True, metavar="YYYY-MM")
    parser.add_argument("--out", type=Path, default=Path("data/history"))
    args = parser.parse_args(argv)

    api_key = os.environ.get("EIA_API_KEY")
    if not api_key:
        parser.error("set the EIA_API_KEY environment variable")
    now = datetime.now(timezone.utc)
    if args.first > args.last or args.last > now:
        parser.error("--from must not be after --to, and --to must not be in the future")

    failed = False
    for start, end in months(args.first, args.last):
        for name, dataset in DATASETS.items():
            # Taken per file, before reading, so it is never later than the data.
            loaded_at = datetime.now(timezone.utc).replace(microsecond=0)
            try:
                rows = eia.fetch(dataset, start, end, api_key)
            except SourceError as exc:
                failed = True
                print(f"FAILED {name} {start:%Y-%m}: {exc}", file=sys.stderr, flush=True)
                continue
            path = save(rows, f"{name}_{start:%Y-%m}", loaded_at, args.out)
            print(f"saved {path.name} ({len(rows):,} rows)", flush=True)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
