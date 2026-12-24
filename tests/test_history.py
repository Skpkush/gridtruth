from datetime import datetime, timedelta, timezone

import pytest

from ingestion import eia, history, weather_history
from ingestion.http import SourceError


def test_months_join_without_gaps_across_a_year_end():
    spans = list(history.months(history.month("2023-12"), history.month("2024-03")))
    assert spans[0][0] == datetime(2023, 12, 1, tzinfo=timezone.utc)
    assert spans[-1][1] == datetime(2024, 3, 31, 23, tzinfo=timezone.utc)
    assert all(b[0] - a[1] == timedelta(hours=1) for a, b in zip(spans, spans[1:]))


def test_a_failed_month_does_not_stop_the_rest(monkeypatch, tmp_path):
    def fetch(dataset, start, end, key):
        if start.month == 1 and dataset is eia.FUEL:
            raise SourceError("down")
        return [{"period": f"{start:%Y-%m-%dT%H}", "value": "1"}]

    monkeypatch.setenv("EIA_API_KEY", "k")
    monkeypatch.setattr(eia, "fetch", fetch)
    args = ["--from", "2022-01", "--to", "2022-02", "--out", str(tmp_path)]
    assert history.main(args) == 1
    assert sorted(p.name.rsplit("_", 1)[0] for p in tmp_path.iterdir()) == [
        "raw_eia_fuel_2022-02",
        "raw_eia_region_2022-01",
        "raw_eia_region_2022-02",
    ]


def test_future_months_are_refused(monkeypatch):
    monkeypatch.setenv("EIA_API_KEY", "k")
    with pytest.raises(SystemExit):
        history.main(["--from", "2022-01", "--to", "2999-01"])


def test_weather_quarters_cover_a_leap_year_and_stop_at_the_last_day():
    last = datetime(2024, 12, 31, tzinfo=timezone.utc)
    spans = list(weather_history.quarters(2024, last))
    assert sum((end - start).days + 1 for start, end in spans) == 366
    assert all(b[0] - a[1] == timedelta(days=1) for a, b in zip(spans, spans[1:]))
    short = list(weather_history.quarters(2024, datetime(2024, 5, 3, tzinfo=timezone.utc)))
    assert short[-1][1].month == 5 and len(short) == 2
