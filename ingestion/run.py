"""Pull every source once and save each as one Parquet file.

    python -m ingestion.run --days 35

One source failing does not lose the others: they are still saved, and the
command exits with status 1 so the scheduled run shows as failed.
"""

import argparse
import json
import os
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq

from ingestion import eia, weather
from ingestion.http import SourceError

HOURS_AHEAD = 48  # day-ahead forecasts are published for future hours
WEATHER_DAYS = 7  # past weather can be re-fetched at any time, so keep this short


def save(rows, name, loaded_at, out_dir):
    """Write rows with their load time. Never overwrites an earlier load."""
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"{name}_{loaded_at:%Y%m%dT%H%M%SZ}.parquet"
    if path.exists():
        raise FileExistsError(path)
    table = pa.Table.from_pylist(rows)
    table = table.append_column(
        "ingested_at", pa.array([loaded_at] * len(rows), pa.timestamp("us", tz="UTC"))
    )
    temporary = path.with_suffix(".tmp")
    pq.write_table(table, temporary, compression="zstd")
    temporary.rename(path)
    return path


def minutes_late(schedule, started):
    """Minutes since the latest time a daily "minute hour * * *" schedule was due."""
    minute, hour = (int(part) for part in schedule.split()[:2])
    due = started.replace(hour=hour, minute=minute, second=0, microsecond=0)
    if due > started:
        due -= timedelta(days=1)
    return int((started - due).total_seconds() // 60)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--days", type=int, default=35, help="days of grid data to re-pull")
    parser.add_argument("--out", type=Path, default=Path("data/raw"))
    parser.add_argument("--manifest", type=Path, help="JSON Lines file to append this load to")
    parser.add_argument("--schedule", help="cron line that started this run, to log how late it is")
    args = parser.parse_args(argv)

    api_key = os.environ.get("EIA_API_KEY")
    if not api_key:
        parser.error("set the EIA_API_KEY environment variable")

    loaded_at = datetime.now(timezone.utc).replace(microsecond=0)
    hour = loaded_at.replace(minute=0, second=0)
    start, end = hour - timedelta(days=args.days), hour + timedelta(hours=HOURS_AHEAD)
    weather_start = hour - timedelta(days=min(args.days, WEATHER_DAYS))

    sources = {
        "raw_eia_region": lambda: eia.fetch(eia.REGION, start, end, api_key),
        "raw_eia_fuel": lambda: eia.fetch(eia.FUEL, start, end, api_key),
        "raw_weather": lambda: weather.fetch(weather_start, end),
    }
    entry = {"ingested_at": loaded_at.isoformat(), "days": args.days, "rows": {}, "failed": []}
    if args.schedule:
        entry["schedule"] = args.schedule
        entry["minutes_late"] = minutes_late(args.schedule, loaded_at)
    for name, fetch in sources.items():
        try:
            rows = fetch()
        except (SourceError, KeyError, TypeError, ValueError) as exc:
            detail = str(exc) if isinstance(exc, SourceError) else type(exc).__name__
            print(f"FAILED {name}: {detail}", file=sys.stderr)
            entry["failed"].append(name)
            continue
        path = save(rows, name, loaded_at, args.out)
        entry["rows"][name] = len(rows)
        print(f"saved {path} ({len(rows):,} rows, {path.stat().st_size / 1e6:.2f} MB)")

    if args.manifest:
        args.manifest.parent.mkdir(parents=True, exist_ok=True)
        with open(args.manifest, "a", encoding="utf-8", newline="\n") as handle:
            handle.write(json.dumps(entry) + "\n")
    return 1 if entry["failed"] else 0


if __name__ == "__main__":
    sys.exit(main())
