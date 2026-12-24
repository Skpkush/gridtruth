import gzip
from datetime import datetime

import pytest
import requests

from ingestion import backfill
from ingestion.http import SourceError

HEADER = (
    '"Balancing Authority","Data Date","Hour Number","UTC Time at End of Hour",'
    '"Demand Forecast (MW)","Demand (MW)","Demand (MW) (Adjusted)"\n'
)
CSV = (HEADER + "PJM,01/01/2025,1,01/01/2025 6:00:00 AM,78898,,81170\n").encode()


class Response:
    status_code = 200

    def __init__(self, body, length=None):
        self.body = body
        self.headers = {"Content-Encoding": "gzip", "Content-Length": str(length or len(body))}
        self.raw = self

    def read(self, decode_content):
        return self.body

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False


def serve(monkeypatch, *responses):
    queue = list(responses)
    monkeypatch.setattr(requests, "get", lambda *a, **k: queue.pop(0))


def test_half_years_stop_at_the_current_one():
    assert list(backfill.half_years(2025, datetime(2026, 3, 1))) == [
        "2025_Jan_Jun",
        "2025_Jul_Dec",
        "2026_Jan_Jun",
    ]


def test_values_stay_text_and_blanks_become_null():
    row = backfill.parse(CSV).to_pylist()[0]
    assert row["demand_forecast_mw"] == "78898"
    assert row["demand_mw"] is None
    assert row["data_date"] == "01/01/2025"


def test_changed_columns_are_rejected():
    with pytest.raises(SourceError, match="demand_mw_adjusted"):
        backfill.parse(CSV.replace(b"(Adjusted)", b"(Fixed)"))


def test_cut_off_download_is_retried(monkeypatch):
    whole = gzip.compress(CSV)
    serve(monkeypatch, Response(whole[:-9], len(whole)), Response(whole))
    assert backfill.download("u", sleep=lambda _: None)[0] == CSV


def test_repeated_cut_off_download_fails(monkeypatch):
    whole = gzip.compress(CSV)
    serve(monkeypatch, *[Response(whole[:-9])] * 4)
    with pytest.raises(SourceError, match="damaged gzip"):
        backfill.download("u", sleep=lambda _: None)
