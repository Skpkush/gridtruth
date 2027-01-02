"""Load Grid-India's daily reports: its own forecast error, and the power supply position.

    python -m ingestion.india --days 45

Each listed report becomes one row, holding the text Grid-India printed. A report that
cannot be fetched or read still gets a row, with the reason in `problem`, so none goes
missing quietly. Needs requirements-india.txt.

Grid-India's file list can go down while the files stay up. --listing reads a saved list.
"""

import argparse
import hashlib
import io
import json
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from threading import Lock

from ingestion.http import SourceError, get_bytes, post_json
from ingestion.run import save

LIST_URL = "https://webapi.grid-india.in/api/v1/file"
FILE_URL = "https://webcdn.grid-india.in/"
READING = Lock()  # the PDF reader allows one thread at a time
FIRST_DAY = date(2023, 10, 1)  # the rule that made Grid-India publish its error began here

PERCENT = r"-?\d+(?:\.\d+)?\s?%"
ERROR_FIELDS = ("demand_label", "demand_day_ahead", "demand_real_time", "energy_day_ahead", "energy_real_time")
# The evening-peak rows are left out: their wording changed twice in August 2026, and nothing uses them.
SUPPLY_LABELS = {
    "energy_met_mu": "energy met",
    "energy_shortage_mu": "energy shortage",
    "max_demand_met_mw": "maximum demand met during the day",
}


def read_date(text):
    """The date in a title or report, such as 31-Mar-2024, 31-Mar-24 or 31.03.24."""
    found = re.search(r"\d{1,2}[-.][A-Za-z0-9]{2,9}[-.]\d{2,4}", text)
    for pattern in ("%d-%b-%Y", "%d-%b-%y", "%d-%B-%Y", "%d-%B-%y", "%d.%m.%y", "%d.%m.%Y", "%d-%m-%Y"):
        try:
            return datetime.strptime(found[0], pattern).date() if found else None
        except ValueError:
            continue
    return None


def read_error_report(content):
    """Read one error report. Values are found by position, because text order varies."""
    import pypdfium2

    page = pypdfium2.PdfDocument(content)[0].get_textpage()
    pieces = []
    for i in range(page.count_rects()):
        left, bottom, right, _ = box = page.get_rect(i)
        text = page.get_text_bounded(*box).strip()
        if re.fullmatch(f"({PERCENT})(\\s+{PERCENT})+", text):  # some files join a whole row
            parts = re.findall(PERCENT, text)
            pieces += [(left + n * (right - left) / len(parts), bottom, part) for n, part in enumerate(parts)]
        else:
            pieces.append((left, bottom, text))
    if not pieces:
        raise ValueError("no text in the PDF")
    row = next((y for _, y, text in pieces if text.startswith("For Date")), None)
    # Joined, because some files store the last digit of the year on its own.
    day = read_date("".join(t for x, y, t in sorted(pieces) if row is not None and abs(y - row) < 4))
    label = next((t for _, _, t in pieces if t.lower() in ("peak demand", "demand met")), None)
    values = [(x, y, t) for x, y, t in pieces if re.fullmatch(PERCENT, t)]
    if not day or not label or len(values) != 4:
        raise ValueError(f"unexpected layout: date {day}, label {label}, {len(values)} percentages")
    # Left to right: day ahead, then real time. Top to bottom: demand, then energy.
    values.sort()
    columns = [[t for _, _, t in sorted(pair, key=lambda v: -v[1])] for pair in (values[:2], values[2:])]
    if values[2][0] - values[1][0] < 20:
        raise ValueError("unexpected layout: the percentages are not in two columns")
    (demand_ahead, energy_ahead), (demand_now, energy_now) = columns
    return day, dict(zip(ERROR_FIELDS, (label, demand_ahead, demand_now, energy_ahead, energy_now), strict=True))


def read_cells(content):
    """The first sheet of an old or new Excel file, as rows of values."""
    if content[:2] == b"PK":
        import openpyxl

        return [list(r) for r in openpyxl.load_workbook(io.BytesIO(content), data_only=True).worksheets[0].values]
    import xlrd

    sheet = xlrd.open_workbook(file_contents=content).sheets()[0]
    return [sheet.row_values(r) for r in range(sheet.nrows)]


def read_supply_report(content):
    """Read the all-India figures from the first table of one daily supply report."""
    rows = [[cell for cell in row if cell not in (None, "")] for row in read_cells(content)[:20]]
    day, found = None, {}
    for row in rows:
        words = " ".join(str(row[0]).lower().split()) if row else ""
        if any("date of reporting" in str(cell).lower() for cell in row):
            reported = row[-1].date() if isinstance(row[-1], datetime) else read_date(str(row[-1]))
            day = reported - timedelta(days=1) if reported else None
        for field, label in SUPPLY_LABELS.items():
            # The last value is the total of the five regions before it.
            if words.startswith(label) and field not in found and len(row) == 7:
                found[field] = str(row[-1])
    if not day or len(found) != len(SUPPLY_LABELS):
        raise ValueError(f"unexpected layout: date {day}, found {sorted(found)}")
    return day, found


# report type: (raw table, file endings to keep, reader, fields)
REPORTS = {
    "DEMAND_FORECAST_ERROR_DAILY": ("raw_india_forecast_error", ("pdf",), read_error_report, ERROR_FIELDS),
    "DAILY_PSP_REPORT": ("raw_india_power_supply", ("xls", "xlsx"), read_supply_report, tuple(SUPPLY_LABELS)),
}


def fetch_listing(today, post=post_json):
    """Every listed file since FIRST_DAY. India's financial years run from April to March."""
    years = range(FIRST_DAY.year, today.year + (today.month >= 4))
    entries = []
    for report in REPORTS:
        for year in years:
            body = {"_source": "GRDW", "_type": report, "_fileDate": f"{year}-{(year + 1) % 100:02d}", "_month": ""}
            entries += post(LIST_URL, body).get("retData") or []
    return entries


def wanted(entries, first_day):
    """One entry per file, for reports about first_day or later. Undated titles are kept."""
    seen = {}
    for entry in entries:
        report, path = REPORTS.get(entry["FileType"]), entry["FilePath"]
        if report and path.lower().endswith(report[1]):
            day = read_date(entry["Title_"])
            if day is None or day >= first_day:
                seen[path] = entry
    return list(seen.values())


def read_entry(entry, get=get_bytes, cache=None):
    """One raw row. Every value is text, as printed."""
    table, _, reader, fields = REPORTS[entry["FileType"]]
    path = entry["FilePath"]
    titled = read_date(entry["Title_"])
    row = {"report_date": titled.isoformat() if titled else "", **dict.fromkeys(fields, ""), "title": entry["Title_"],
           "listed_on": entry.get("Field2") or "", "file_path": path, "file_sha256": "", "problem": ""}
    kept = cache / f"{hashlib.sha256(path.encode()).hexdigest()[:24]}.{path.rsplit('.', 1)[1]}" if cache else None
    try:
        if kept and kept.exists():
            content = kept.read_bytes()
        else:
            content = get(FILE_URL + path.replace(" ", "%20"))
            if kept:
                part = kept.with_suffix(".part")
                part.write_bytes(content)
                part.replace(kept)
        row["file_sha256"] = hashlib.sha256(content).hexdigest()
        with READING:
            day, values = reader(content)
        # The date inside the report wins. Some titles on the list are a day or more out.
        row.update(values, report_date=day.isoformat())
    except SourceError as exc:
        row["problem"] = str(exc).rsplit(": ", 1)[-1]
    except Exception as exc:  # a damaged file can fail in many ways inside the PDF and Excel readers
        row["problem"] = f"{type(exc).__name__}: {exc}"[:200]
    return table, row


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--days", type=int, help="only reports about the last N days (default: all)")
    parser.add_argument("--listing", type=Path, help="saved JSON list of entries to use instead of the live one")
    parser.add_argument("--keep", type=Path, help="folder to keep the original files in, and reuse them from")
    parser.add_argument("--out", type=Path, default=Path("data/raw"))
    args = parser.parse_args(argv)

    loaded_at = datetime.now(timezone.utc).replace(microsecond=0)
    today = loaded_at.date()
    try:
        entries = json.loads(args.listing.read_text("utf-8")) if args.listing else fetch_listing(today)
    except SourceError as exc:
        print(f"FAILED file list: {exc}", file=sys.stderr)
        return 1
    first_day = max(FIRST_DAY, today - timedelta(days=args.days)) if args.days else FIRST_DAY
    chosen = wanted(entries, first_day)
    if args.keep:
        args.keep.mkdir(parents=True, exist_ok=True)

    tables = {}
    with ThreadPoolExecutor(4) as pool:  # a few at a time, to go easy on the server
        for table, row in pool.map(lambda entry: read_entry(entry, cache=args.keep), chosen):
            tables.setdefault(table, []).append(row)
    for table, rows in tables.items():
        problems = [row for row in rows if row["problem"]]
        path = save(rows, table, loaded_at, args.out)
        print(f"saved {path} ({len(rows):,} reports, {len(problems)} with a problem)")
        for row in problems[:20]:
            print(f"  {row['title']}: {row['problem']}", file=sys.stderr)
    # A few bad files are normal. Nothing readable at all means the source or the layout has changed.
    unreadable = [table for table, rows in tables.items() if all(row["problem"] for row in rows)]
    if unreadable or not tables:
        print(f"FAILED: nothing readable for {', '.join(unreadable) or 'any report'}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
