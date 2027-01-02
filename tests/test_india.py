import io
import json
from datetime import date, datetime

import openpyxl
import pytest

from ingestion import india, load
from ingestion.http import SourceError


def pdf(*pieces):
    """A one-page PDF with each text at its own position, like Grid-India's reports."""
    text = "".join(f"BT /F1 9 Tf {x} {y} Td ({t}) Tj ET\n" for x, y, t in pieces).encode()
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 600 800] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>",
        b"<< /Length %d >>\nstream\n%s\nendstream" % (len(text), text),
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    body, offsets = b"%PDF-1.4\n", []
    for number, item in enumerate(objects, 1):
        offsets.append(len(body))
        body += b"%d 0 obj\n%s\nendobj\n" % (number, item)
    table = b"".join(b"%010d 00000 n \n" % offset for offset in offsets)
    return body + b"xref\n0 6\n0000000000 65535 f \n" + table + b"trailer << /Size 6 /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF" % len(body)


REPORT = [
    (120, 506, "For Date : 13-Nov-2026"), (278, 481, "Day Ahead"), (363, 481, "Real time"),
    # Written out of order on purpose: older files list the values this way.
    (372, 471, "0.5%"), (291, 471, "2.9%"), (372, 460, "0.1%"), (162, 471, "Demand Met"),
    (143, 460, "Energy Consumption"), (291, 460, "3.0%"),
]


def sheet(reported="14-Nov-2026", energy=4000.5):
    book = openpyxl.Workbook()
    rows = [
        ["Report for previous day", None, "Date of Reporting:", reported],
        [None, "NR", "WR", "SR", "ER", "NER", "TOTAL"],
        ["Demand Met during Evening Peak hrs(MW)", 1, 1, 1, 1, 1, 200000],
        ["Peak Shortage (MW)", 0, 0, 0, 0, 0, 39],
        ["Energy Met (MU)", 1, 1, 1, 1, 1, energy],
        ["Energy Shortage (MU)", 0, 0, 0, 0, 0, 0.67],
        ["Maximum Demand Met During the Day (MW)", 1, 1, 1, 1, 1, 210000],
    ]
    for row in rows:
        book.active.append(row)
    out = io.BytesIO()
    book.save(out)
    return out.getvalue()


def entry(title="13-Nov-26", path="files/a b.pdf", kind="DEMAND_FORECAST_ERROR_DAILY"):
    return {"FileType": kind, "Title_": title, "FilePath": path, "Field2": "2026-11-14"}


@pytest.mark.parametrize("text, day", [
    ("31-Mar-2024", date(2024, 3, 31)), ("31-Mar-25", date(2025, 3, 31)), ("30-July-25", date(2025, 7, 30)),
    ("31.03.24_NLDC_PSP", date(2024, 3, 31)), ("no date", None), ("99-Foo-26", None),
])
def test_dates_in_every_style(text, day):
    assert india.read_date(text) == day


def test_error_report_is_read_by_position():
    day, values = india.read_error_report(pdf(*REPORT))
    assert day == date(2026, 11, 13)
    assert values == {"demand_label": "Demand Met", "demand_day_ahead": "2.9%", "demand_real_time": "0.5%",
                      "energy_day_ahead": "3.0%", "energy_real_time": "0.1%"}


def test_error_report_with_each_row_joined_together():
    joined = [p for p in REPORT if "%" not in p[2]] + [(291, 471, "4.2%     1.2%"), (291, 460, "1.5%     0.7%")]
    _, values = india.read_error_report(pdf(*joined))
    assert list(values.values()) == ["Demand Met", "4.2%", "1.2%", "1.5%", "0.7%"]


def test_error_report_with_a_split_year():
    split = [(120, 506, "For Date : 13-Nov-202"), (230, 506, "6"), *REPORT[1:]]
    assert india.read_error_report(pdf(*split))[0] == date(2026, 11, 13)


def test_error_report_with_a_missing_value_is_refused():
    with pytest.raises(ValueError, match="3 percentages"):
        india.read_error_report(pdf(*REPORT[:-1]))


@pytest.mark.parametrize("reported", ["14-Nov-2026", datetime(2026, 11, 14)])
def test_supply_report_is_about_the_day_before_it_was_written(reported):
    day, values = india.read_supply_report(sheet(reported))
    assert day == date(2026, 11, 13)
    assert values["energy_met_mu"] == "4000.5"
    assert values["max_demand_met_mw"] == "210000"


def test_a_failed_report_keeps_its_row_and_reason():
    def refuse(url):
        assert url.endswith("files/a%20b.pdf")
        raise SourceError(f"{url}: HTTP 404")

    _, missing = india.read_entry(entry(), get=refuse)
    assert (missing["report_date"], missing["problem"], missing["energy_day_ahead"]) == ("2026-11-13", "HTTP 404", "")
    _, damaged = india.read_entry(entry(), get=lambda url: b"not a pdf")
    assert damaged["problem"]
    _, mismatch = india.read_entry(entry(title="12-Nov-26"), get=lambda url: pdf(*REPORT))
    assert (mismatch["report_date"], mismatch["problem"]) == ("2026-11-13", "")  # the report beats its title


def test_rows_match_the_raw_tables():
    for kind, path, content in (("DEMAND_FORECAST_ERROR_DAILY", "a.pdf", pdf(*REPORT)), ("DAILY_PSP_REPORT", "a.xlsx", sheet())):
        table, row = india.read_entry(entry(path=path, kind=kind), get=lambda url, c=content: c)
        assert row["problem"] == ""
        assert list(row) == [column.split()[0] for column in load.COLUMNS[table].split(", ")]
        assert all(isinstance(value, str) for value in row.values())


def test_wanted_skips_old_days_copies_and_other_formats():
    entries = [entry(), entry(), entry(title="01-Jan-26", path="old.pdf"), entry(path="x.xls"),
               entry(title="13.11.26_NLDC_PSP", path="p.pdf", kind="DAILY_PSP_REPORT"), entry(title="undated", path="u.pdf")]
    assert [e["FilePath"] for e in india.wanted(entries, date(2026, 11, 1))] == ["files/a b.pdf", "u.pdf"]


def test_listing_asks_for_each_financial_year():
    asked = []
    india.fetch_listing(date(2026, 2, 1), post=lambda url, body: asked.append(body["_fileDate"]) or {"retData": None})
    assert asked == ["2023-24", "2024-25", "2025-26"] * 2


@pytest.mark.parametrize("content, status", [(pdf(*REPORT), 0), (b"changed", 1)])
def test_run_fails_only_when_nothing_can_be_read(tmp_path, monkeypatch, content, status):
    listing = tmp_path / "list.json"
    listing.write_text(json.dumps([entry()]))
    monkeypatch.setattr(india.read_entry, "__defaults__", (lambda url: content, None))
    assert india.main(["--listing", str(listing), "--out", str(tmp_path / "raw")]) == status
    assert len(list((tmp_path / "raw").glob("raw_india_forecast_error_*.parquet"))) == 1  # kept either way
