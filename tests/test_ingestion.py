from datetime import datetime, timedelta, timezone

import pyarrow.parquet as pq
import pytest
import requests

from ingestion import eia, http, run, weather
from ingestion.http import SourceError

START = datetime(2026, 1, 1, tzinfo=timezone.utc)


def row(i, value="5"):
    return {"period": "2026-01-01T00", "respondent": f"BA{i}", "type": "D", "value": value}


def paged(rows, total=None, size=2):
    def get(url, params):
        offset = params["offset"]
        return {
            "response": {
                "total": str(len(rows) if total is None else total),
                "data": rows[offset : offset + size],
            }
        }

    return get


def test_windows_cover_every_hour_once():
    end = START + timedelta(hours=30)
    hours = []
    for first, last in eia.windows(START, end, 12):
        while first <= last:
            hours.append(first)
            first += timedelta(hours=1)
    assert hours == [START + timedelta(hours=h) for h in range(31)]


def test_paging_collects_every_row():
    rows = [row(i) for i in range(5)]
    assert eia.fetch_window(eia.REGION, START, START, "k", paged(rows)) == rows


def test_short_response_is_rejected():
    with pytest.raises(SourceError, match="got 3 rows, source reports 4"):
        eia.fetch_window(eia.REGION, START, START, "k", paged([row(i) for i in range(3)], 4))


def test_duplicate_keys_are_kept_with_a_warning(capsys):
    rows = [row(1), row(1, "6")]
    assert eia.fetch_window(eia.REGION, START, START, "k", paged(rows)) == rows
    assert "1 duplicate keys kept" in capsys.readouterr().err


def test_api_key_never_appears_in_errors(monkeypatch):
    def fail(url, params, timeout):
        raise requests.ConnectionError(f"{url}?api_key={params['api_key']}")

    monkeypatch.setattr(requests, "get", fail)
    with pytest.raises(SourceError) as error:
        http.get_json("https://example.test", {"api_key": "SECRET"}, sleep=lambda _: None)
    assert "SECRET" not in str(error.value)


def test_weather_rows_keep_their_location():
    places = [{"location_id": x, "latitude": "1", "longitude": "2"} for x in ("a", "b")]

    def get(url, params):
        return [
            {
                "hourly": {
                    "time": ["2026-01-01T00:00"],
                    "temperature_2m": [t],
                    "temperature_2m_previous_day1": [None],
                }
            }
            for t in (1.0, 2.0)
        ]

    rows = weather.fetch(START, START, locations=places, get=get)
    assert [(r["location_id"], r["temperature_2m"]) for r in rows] == [("a", 1.0), ("b", 2.0)]


def test_locations_are_unique_and_in_the_lower_48():
    places = weather.load_locations()
    assert len({p["location_id"] for p in places}) == len(places)
    for p in places:
        assert 24 < float(p["latitude"]) < 50 and -125 < float(p["longitude"]) < -66


def test_one_failed_source_keeps_the_others(monkeypatch, tmp_path):
    def fetch(dataset, *args):
        if dataset is eia.FUEL:
            raise SourceError("down")
        return [row(1, None), row(2)]

    monkeypatch.setenv("EIA_API_KEY", "k")
    monkeypatch.setattr(eia, "fetch", fetch)
    monkeypatch.setattr(weather, "fetch", lambda *a: [{"period": "x", "temperature_2m": 1.0}])
    manifest = tmp_path / "m.jsonl"
    assert run.main(["--out", str(tmp_path), "--manifest", str(manifest)]) == 1

    files = sorted(p.name.rsplit("_", 1)[0] for p in tmp_path.glob("*.parquet"))
    assert files == ["raw_eia_region", "raw_weather"]
    table = pq.read_table(next(tmp_path.glob("raw_eia_region*")))
    assert table["value"].to_pylist() == [None, "5"]
    assert table["ingested_at"].null_count == 0
    assert '"failed": ["raw_eia_fuel"]' in manifest.read_text()


def test_a_load_is_never_overwritten(tmp_path):
    run.save([row(1)], "raw", START, tmp_path)
    with pytest.raises(FileExistsError):
        run.save([row(2)], "raw", START, tmp_path)


@pytest.mark.parametrize("started, expected", [
    (datetime(2026, 12, 24, 16, 34, 51, tzinfo=timezone.utc), 437),
    (datetime(2026, 12, 24, 9, 17, tzinfo=timezone.utc), 0),
    (datetime(2026, 12, 25, 1, 17, tzinfo=timezone.utc), 960),  # after midnight
])
def test_lateness_is_measured_from_the_last_due_time(started, expected):
    assert run.minutes_late("17 9 * * *", started) == expected
