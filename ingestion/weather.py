"""Hourly temperature, and the same hour as predicted 24 hours earlier (Open-Meteo)."""

import csv
from pathlib import Path

from ingestion.http import SourceError, get_json

URL = "https://previous-runs-api.open-meteo.com/v1/forecast"
LOCATIONS = Path(__file__).with_name("weather_locations.csv")
# Pinned so the daily pull and the 2022 backfill use the same weather model.
MODEL = "gfs_seamless"
FIELDS = ("temperature_2m", "temperature_2m_previous_day1")
BATCH = 40


def load_locations(path=LOCATIONS):
    with open(path, encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def fetch(start, end, *, locations=None, get=get_json):
    locations = locations or load_locations()
    rows = []
    for i in range(0, len(locations), BATCH):
        batch = locations[i : i + BATCH]
        payload = get(
            URL,
            {
                "latitude": ",".join(p["latitude"] for p in batch),
                "longitude": ",".join(p["longitude"] for p in batch),
                "hourly": ",".join(FIELDS),
                "models": MODEL,
                "timezone": "GMT",
                "start_date": start.date().isoformat(),
                "end_date": end.date().isoformat(),
            },
        )
        results = payload if isinstance(payload, list) else [payload]
        if len(results) != len(batch):
            raise SourceError(f"weather: asked for {len(batch)} places, got {len(results)}")
        for place, result in zip(batch, results):
            hourly = result["hourly"]
            for time, actual, predicted in zip(
                hourly["time"], *(hourly[f] for f in FIELDS), strict=True
            ):
                rows.append(
                    {
                        "period": time,
                        "location_id": place["location_id"],
                        "model": MODEL,
                        "temperature_2m": actual,
                        "temperature_2m_previous_day1": predicted,
                    }
                )
    if not any(r["temperature_2m"] is not None for r in rows):
        raise SourceError("weather: no temperatures returned")
    return rows
