"""Load past temperatures from Open-Meteo, one Parquet file per year.

    python -m ingestion.weather_history --from-year 2022

Files have the same columns as the daily pulls. The whole history costs about 3,000 of
Open-Meteo's 10,000 free calls a day, and the pause keeps it under 600 a minute.
"""

import argparse
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

from ingestion import weather
from ingestion.http import SourceError, get_json
from ingestion.run import save

PAUSE_SECONDS = 7  # one request is 40 cities for up to 92 days, about 53 calls


def quarters(year, last_day):
    for month in (1, 4, 7, 10):
        start = datetime(year, month, 1, tzinfo=timezone.utc)
        following = (start + timedelta(days=93)).replace(day=1)
        end = min(following - timedelta(days=1), last_day)
        if start <= end:
            yield start, end


def paced(url, params):
    time.sleep(PAUSE_SECONDS)
    return get_json(url, params, timeout=120)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--from-year", type=int, default=2022)
    parser.add_argument("--out", type=Path, default=Path("data/history"))
    args = parser.parse_args(argv)

    now = datetime.now(timezone.utc).replace(microsecond=0)
    yesterday = now.replace(hour=0, minute=0, second=0) - timedelta(days=1)
    failed = False
    for year in range(args.from_year, yesterday.year + 1):
        try:
            rows = [
                row
                for start, end in quarters(year, yesterday)
                for row in weather.fetch(start, end, get=paced)
            ]
        except SourceError as exc:
            failed = True
            print(f"FAILED {year}: {exc}", file=sys.stderr, flush=True)
            continue
        path = save(rows, f"raw_weather_{year}", now, args.out)
        print(f"saved {path.name} ({len(rows):,} rows)", flush=True)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
