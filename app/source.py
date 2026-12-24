"""Fetch the exported files that the daily job publishes."""

import os
import tempfile
from pathlib import Path

import requests

from app import metrics

URL = "https://codeload.github.com/Skpkush/gridtruth/zip/refs/heads/web-data"
LAST_GOOD = Path(tempfile.gettempdir()) / "gridtruth-web-data.zip"


def fetch(url=URL, last_good=LAST_GOOD):
    """Download the latest export. If that fails, fall back to the last one that worked."""
    # A unique name, so two visitors loading at once cannot spoil each other's file.
    handle, name = tempfile.mkstemp(suffix=".zip", dir=last_good.parent)
    part = Path(name)
    try:
        with os.fdopen(handle, "wb") as file:
            response = requests.get(url, timeout=30)
            response.raise_for_status()
            file.write(response.content)
        data = metrics.load(part)
        part.replace(last_good)
        return data
    except Exception:
        part.unlink(missing_ok=True)
        if last_good.exists():
            return metrics.load(last_good)
        raise
