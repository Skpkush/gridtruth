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
    return frame.assign(local_date=pd.to_datetime(frame["local_date"]))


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
    pd.DataFrame([(c, 2026, h, 100.0, 10.0, 10.0) for c in codes for h in range(24)],
                 columns=["ba_code", "year", "local_hour", "demand_mwh", "error_mwh", "absolute_error_mwh"]
                 ).to_parquet(tmp_path / "hour_of_day.parquet")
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


def test_headline_leaves_out_the_two_operators_only_in_its_second_figure(files, monkeypatch):
    """Two more operators, each missing by 54%, lift the average from 10% to 12%."""
    for name in ("operators", "daily", "hour_of_day"):
        rows = pd.read_parquet(files / f"{name}.parquet")
        copies = [rows[rows["ba_code"] == "B00"].assign(ba_code=code) for code in ("SWPP", "CISO")]
        for copy in copies:
            if "error_mwh" in copy:
                copy[["error_mwh", "absolute_error_mwh"]] = 54.0
        pd.concat([rows, *copies]).to_parquet(files / f"{name}.parquet")
    page = open_page(files, monkeypatch)
    assert "by 12.0%. Without two operators, 10.0%." in page.title[0].value
    assert "What happened at the two operators" in [h.value for h in page.header]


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
