"""Figures on the web page, worked out from the exported files.

Definitions match the Power BI report: add up MWh first, divide once at the end.
Error is actual demand minus the forecast, so a positive lean is an under-forecast.
"""

import io
import zipfile
from pathlib import Path

import pandas as pd

FILES = ("operators", "daily", "hour_of_day", "corrected_hour_of_day", "recent", "weather", "faults")
# A day counts as complete once this many operators have nearly all their hours.
COMPLETE_OPERATORS = 40
COMPLETE_HOURS = 23


def load(source):
    """Read the exported files from a folder, or from a zip of the web-data branch."""
    source = Path(source)
    if source.suffix == ".zip":
        with zipfile.ZipFile(source) as archive:
            members = {Path(member).name: member for member in archive.namelist()}
            data = {name: pd.read_parquet(io.BytesIO(archive.read(members[f"{name}.parquet"]))) for name in FILES}
    else:
        data = {name: pd.read_parquet(source / f"{name}.parquet") for name in FILES}
    data["daily"]["local_date"] = pd.to_datetime(data["daily"]["local_date"])
    return data


def ranked_codes(operators):
    return set(operators.loc[operators["ranking_group"] == "ranked", "ba_code"])


def latest_day(daily):
    full = daily[daily["hours_compared"] >= COMPLETE_HOURS]
    operators = full.groupby("local_date")["ba_code"].nunique()
    return operators[operators >= COMPLETE_OPERATORS].index.max()


def last_12_months(daily, day):
    return daily[(daily["local_date"] > day - pd.DateOffset(months=12)) & (daily["local_date"] <= day)]


def corrected(daily):
    """The daily rows with known reporting faults put right, under the same column names."""
    sums = ["demand_mwh", "error_mwh", "absolute_error_mwh"]
    return daily.drop(columns=sums).rename(columns={f"corrected_{name}": name for name in sums})


def miss(rows):
    """Absolute error as a share of demand."""
    demand = rows["demand_mwh"].sum()
    return rows["absolute_error_mwh"].sum() / demand if demand else None


def lean(rows):
    """Error as a share of demand, keeping its sign."""
    demand = rows["demand_mwh"].sum()
    return rows["error_mwh"].sum() / demand if demand else None


def miss_by(rows, keys):
    sums = rows.groupby(keys, as_index=False)[["absolute_error_mwh", "error_mwh", "demand_mwh"]].sum()
    sums = sums[sums["demand_mwh"] > 0]
    return sums.assign(
        miss=sums["absolute_error_mwh"] / sums["demand_mwh"],
        lean=sums["error_mwh"] / sums["demand_mwh"],
    )


def miss_by_month(rows):
    return miss_by(rows.assign(month=rows["local_date"].dt.to_period("M").dt.to_timestamp()), "month")


def revisions(daily):
    """Share of tracked hours whose demand changed after it was first seen."""
    sums = daily.groupby("ba_code", as_index=False)[["hours_tracked", "hours_revised"]].sum()
    sums = sums[sums["hours_tracked"] > 0]
    return sums.assign(rate=sums["hours_revised"] / sums["hours_tracked"])
