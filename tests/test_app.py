import zipfile
from pathlib import Path

import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

from app import export, metrics, source

PAGE = str(Path(__file__).parent.parent / "app" / "streamlit_app.py")


def daily(rows):
    columns = ["ba_code", "local_date", "hours_compared", "demand_mwh", "error_mwh", "absolute_error_mwh", "hours_tracked", "hours_revised"]
    frame = pd.DataFrame(rows, columns=columns)
    sums = ["demand_mwh", "error_mwh", "absolute_error_mwh"]
    return frame.assign(local_date=pd.to_datetime(frame["local_date"]), **{f"corrected_{c}": frame[c] for c in sums})


def test_miss_weights_by_demand_instead_of_averaging_ratios():
    rows = daily([("A", "2026-01-01", 24, 900.0, 0.0, 9.0, 0, 0), ("B", "2026-01-01", 24, 100.0, -50.0, 50.0, 0, 0)])
    assert metrics.miss(rows) == pytest.approx(0.059)
    assert metrics.lean(rows) == pytest.approx(-0.05)


def test_miss_is_empty_without_demand():
    assert metrics.miss(daily([("A", "2026-01-01", 0, None, None, None, 0, 0)])) is None


def test_latest_day_skips_days_with_missing_hours_or_operators():
    rows = [(f"B{i}", "2026-01-01", 23, 1.0, 0.0, 0.0, 0, 0) for i in range(40)]
    rows += [(f"B{i}", "2026-01-02", 24 if i else 22, 1.0, 0.0, 0.0, 0, 0) for i in range(40)]
    assert metrics.latest_day(daily(rows)) == pd.Timestamp("2026-01-01")


def test_last_12_months_leaves_out_the_same_day_a_year_ago():
    rows = daily([("A", d, 24, 1.0, 0.0, 0.0, 0, 0) for d in ("2025-01-02", "2025-01-03", "2026-01-02", "2026-01-03")])
    kept = metrics.last_12_months(rows, pd.Timestamp("2026-01-02"))
    assert list(kept["local_date"].dt.strftime("%Y-%m-%d")) == ["2025-01-03", "2026-01-02"]


def test_typical_day_charts_wait_for_enough_of_a_new_year():
    assert metrics.chart_year(pd.Timestamp("2027-01-01")) == 2026
    assert metrics.chart_year(pd.Timestamp("2027-04-01")) == 2027


def test_revisions_leave_out_operators_with_no_tracked_hours():
    rows = daily([("A", "2026-01-01", 24, 1.0, 0.0, 0.0, 10, 2), ("B", "2026-01-01", 24, 1.0, 0.0, 0.0, 0, 0)])
    assert metrics.revisions(rows).set_index("ba_code")["rate"].to_dict() == {"A": 0.2}


def test_export_rejects_unexpected_schema_names():
    with pytest.raises(ValueError):
        export.export("analytics; drop table x")


@pytest.fixture
def files(tmp_path):
    """42 ranked operators missing by 10%, one unranked operator missing by 90%, and one with no weather score."""
    codes = [f"B{i:02}" for i in range(42)] + ["BAD"]
    pd.DataFrame({
        "ba_code": codes, "ba_name": [f"Operator {c}" for c in codes], "region_name": "Region",
        "ranking_group": ["ranked"] * 42 + ["not_comparable"],
    }).to_parquet(tmp_path / "operators.parquet")
    daily([
        (c, d, 24, 100.0, -90.0 if c == "BAD" else 10.0, 90.0 if c == "BAD" else 10.0, 24, 6)
        for c in codes for d in ("2026-01-30", "2026-02-01")
    ]).to_parquet(tmp_path / "daily.parquet")
    pd.DataFrame([(c, 2025, h, 100.0, 10.0, 10.0) for c in codes for h in range(24)],
                 columns=["ba_code", "year", "local_hour", "demand_mwh", "error_mwh", "absolute_error_mwh"]
                 ).to_parquet(tmp_path / "hour_of_day.parquet")
    pd.read_parquet(tmp_path / "hour_of_day.parquet").head(0).to_parquet(tmp_path / "corrected_hour_of_day.parquet")
    pd.DataFrame(columns=["ba_code", "series", "fix", "evidence", "is_applied", "first_hour_utc", "last_hour_utc", "note"]
                 ).to_parquet(tmp_path / "faults.parquet")
    pd.DataFrame([(c, t, 100.0, 90.0) for c in codes for t in pd.date_range("2026-01-31", periods=48, freq="h", tz="UTC")],
                 columns=["ba_code", "period_utc", "demand_mwh", "forecast_mwh"]).to_parquet(tmp_path / "recent.parquet")
    pd.DataFrame([(c, 100, 0.02) for c in codes if c != "B00"], columns=["ba_code", "hours_scored", "explained_share"]
                 ).to_parquet(tmp_path / "weather.parquet")
    return tmp_path


def open_page(folder, monkeypatch):
    monkeypatch.setenv("GRIDTRUTH_DATA", str(folder))
    page = AppTest.from_file(PAGE, default_timeout=30).run()
    assert not page.exception
    return page


def test_page_leaves_unranked_operators_out_of_national_figures(files, monkeypatch):
    page = open_page(files, monkeypatch)
    assert "missed demand by 10.0%" in page.title[0].value
    assert [m.value for m in page.metric[:3]] == ["2.0%", "+10.0%", "25.0%"]


def add_faults(files):
    """Two more operators, each published as missing by 54%. California's is corrected to 10%. SPP has no fair comparison left."""
    daily_sums = ["corrected_demand_mwh", "corrected_error_mwh", "corrected_absolute_error_mwh"]
    for name in ("operators", "daily", "hour_of_day"):
        rows = pd.read_parquet(files / f"{name}.parquet")
        copies = [rows[rows["ba_code"] == "B00"].assign(ba_code=code) for code in ("SWPP", "CISO")]
        for copy in copies:
            if "error_mwh" in copy:
                copy[["error_mwh", "absolute_error_mwh"]] = 54.0
        if name == "daily":
            copies[0][daily_sums] = float("nan")
        pd.concat([rows, *copies]).to_parquet(files / f"{name}.parquet")
    hours = pd.read_parquet(files / "hour_of_day.parquet")
    hours[hours["ba_code"] == "B00"].assign(ba_code="CISO").to_parquet(files / "corrected_hour_of_day.parquet")
    pd.DataFrame([
        ("CISO", "demand", "shift", "operator_data", True, None, None, "Demand is late."),
        ("SWPP", "forecast", "leave_out", "other_audit", True, None, None, "The forecast jumped."),
        ("B01", "forecast", "shift", "pattern", False, None, None, "Looks early."),
    ], columns=["ba_code", "series", "fix", "evidence", "is_applied", "first_hour_utc", "last_hour_utc", "note"]
    ).to_parquet(files / "faults.parquet")


def test_headline_compares_published_and_corrected_figures(files, monkeypatch):
    add_faults(files)
    page = open_page(files, monkeypatch)
    assert "by 12.0%. Fix the reporting faults and it is 10.0%." in page.title[0].value
    assert "What is wrong in the published numbers" in [h.value for h in page.header]


@pytest.mark.parametrize(("code", "expected"), [
    ("CISO", "the 12-month miss is 10.0%"), ("SWPP", "No fair comparison is left"), ("B01", "nothing is corrected"),
])
def test_page_explains_a_known_fault_for_the_chosen_operator(files, monkeypatch, code, expected):
    add_faults(files)
    page = open_page(files, monkeypatch)
    assert not page.info
    page.selectbox[0].set_value(code).run()
    assert not page.exception
    assert expected in page.info[0].value


def test_page_warns_about_an_unranked_operator_and_handles_no_weather_score(files, monkeypatch):
    page = open_page(files, monkeypatch)
    page.selectbox[0].set_value("BAD").run()
    assert not page.exception
    assert page.warning and page.metric[3].value == "90.0%"
    page.selectbox[0].set_value("B00").run()
    assert not page.exception and not page.warning
    assert page.metric[5].value == "No data"


def test_page_shows_a_message_when_files_are_missing(tmp_path, monkeypatch):
    assert "could not be loaded" in open_page(tmp_path, monkeypatch).error[0].value


class Reply:
    def __init__(self, content):
        self.content = content

    def raise_for_status(self):
        if self.content is None:
            raise source.requests.HTTPError("503")


def published(files, path):
    """The files as GitHub packs them: a zip with one top folder."""
    with zipfile.ZipFile(path, "w") as archive:
        for file in files.glob("*.parquet"):
            archive.write(file, f"gridtruth-web-data/{file.name}")
    return path.read_bytes()


@pytest.mark.parametrize("bad", [None, b"not a zip"])
def test_fetch_keeps_the_last_good_download(files, tmp_path, monkeypatch, bad):
    last_good = tmp_path / "last.zip"
    monkeypatch.setattr(source.requests, "get", lambda *a, **k: Reply(bad))
    with pytest.raises(Exception):
        source.fetch(last_good=last_good)
    good = published(files, tmp_path / "published.zip")
    monkeypatch.setattr(source.requests, "get", lambda *a, **k: Reply(good))
    assert len(source.fetch(last_good=last_good)["operators"]) == 43
    monkeypatch.setattr(source.requests, "get", lambda *a, **k: Reply(bad))
    assert len(source.fetch(last_good=last_good)["operators"]) == 43
    assert {p.name for p in tmp_path.glob("*.zip")} == {"last.zip", "published.zip"}


def add_countries(files):
    """India misses by 3% on two of three days. The US misses by 1% once faults are put right, and lacks the third day."""
    pd.DataFrame([
        ("IN", "2026-01-30", 1.0, 0.03, None, 0.001, None, True), ("US", "2026-01-30", 1.0, 0.05, 0.01, None, None, True),
        ("IN", "2026-02-01", 1.0, 0.03, None, 0.001, "Holi", True), ("US", "2026-02-01", 1.0, 0.05, 0.01, None, None, True),
        ("IN", "2026-02-02", 1.0, 0.20, None, 0.001, None, True), ("US", "2026-02-02", 1.0, 0.20, 0.20, None, None, False),
        ("IN", "2026-02-03", 1.0, None, None, 0.001, None, False), ("US", "2026-02-03", 1.0, 0.20, 0.20, None, None, True),
    ], columns=["country_code", "local_date", "energy_mwh", "energy_error_share", "corrected_error_share", "shortage_share",
                "holiday_name", "is_complete"]).to_parquet(files / "countries.parquet")


def test_country_page_uses_only_days_both_countries_have(files, monkeypatch):
    add_countries(files)
    monkeypatch.setenv("GRIDTRUTH_DATA", str(files))
    page = AppTest.from_file(str(Path(PAGE).parent / "india_page.py"), default_timeout=30).run()
    assert not page.exception
    assert "miss by 3.0% of the day's electricity. US forecasts miss by 1.0%." in page.title[0].value
    assert "same 2 days" in page.markdown[0].value
    assert "3 largest operators miss by 10.0% to 10.0%" in page.markdown[0].value  # every ranked operator here misses by 10%


def test_holidays_are_counted_for_each_country(files):
    add_countries(files)
    effect = metrics.holiday_effect(metrics.both_countries(metrics.load(files)["countries"]))
    assert list(effect["days"]) == [1, 1, 0, 2]


def test_change_needs_two_full_years():
    days = pd.DataFrame({"india": 0.02}, index=pd.date_range("2024-01-01", "2026-01-01"))
    days.loc["2025-01-02":, "india"] = 0.01
    assert metrics.last_two_years(days, "india") == pytest.approx((0.01, 0.02))
    assert metrics.last_two_years(days["2024-06-01":], "india")[1] is None
