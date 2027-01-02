"""Figures on the web page, worked out from the exported files.

Definitions match the Power BI report: add up MWh first, divide once at the end.
Error is actual demand minus the forecast, so a positive lean is an under-forecast.
"""

import io
import zipfile
from pathlib import Path

import pandas as pd

FILES = ("operators", "daily", "hour_of_day", "corrected_hour_of_day", "recent", "weather", "faults")
# Newer than the rest. The page works without it until the first export that has it.
OPTIONAL = ("countries",)
# A day counts as complete once this many operators have nearly all their hours.
COMPLETE_OPERATORS = 40
COMPLETE_HOURS = 23


def load(source):
    """Read the exported files from a folder, or from a zip of the web-data branch."""
    source = Path(source)
    if source.suffix == ".zip":
        with zipfile.ZipFile(source) as archive:
            members = {Path(member).name: member for member in archive.namelist()}
            names = FILES + tuple(name for name in OPTIONAL if f"{name}.parquet" in members)
            data = {name: pd.read_parquet(io.BytesIO(archive.read(members[f"{name}.parquet"]))) for name in names}
    else:
        names = FILES + tuple(name for name in OPTIONAL if (source / f"{name}.parquet").exists())
        data = {name: pd.read_parquet(source / f"{name}.parquet") for name in names}
    for name in ("daily", "countries"):
        if name in data:
            data[name]["local_date"] = pd.to_datetime(data[name]["local_date"])
    return data


def ranked_codes(operators):
    return set(operators.loc[operators["ranking_group"] == "ranked", "ba_code"])


def latest_day(daily):
    full = daily[daily["hours_compared"] >= COMPLETE_HOURS]
    operators = full.groupby("local_date")["ba_code"].nunique()
    return operators[operators >= COMPLETE_OPERATORS].index.max()


def chart_year(day):
    """The year for charts of a typical day. Until April, this year has too few days to be typical."""
    return day.year if day.month >= 4 else day.year - 1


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


def both_countries(countries):
    """One row per day that India and the US both have, with each country's day-ahead energy error."""
    complete = countries[countries["is_complete"]].set_index("local_date")
    india, us = (complete[complete["country_code"] == code] for code in ("IN", "US"))
    return pd.DataFrame({
        "india": india["energy_error_share"],
        "us_published": us["energy_error_share"],
        "us": us["corrected_error_share"],
        "shortage": india["shortage_share"],
        "india_holiday": india["holiday_name"],
        "us_holiday": us["holiday_name"],
    }).dropna(subset=["india", "us_published", "us"]).sort_index()


def largest_operators(daily, operators, days, count=3):
    """The largest ranked US operators, measured the same way on the same days.

    Operators with no fair comparison on more than a tenth of those days are skipped."""
    rows = corrected(daily[daily["ba_code"].isin(ranked_codes(operators)) & daily["local_date"].isin(days.index)])
    rows = rows[(rows["demand_mwh"] > 0) & (rows["hours_compared"] >= COMPLETE_HOURS)]
    rows = rows.assign(error=rows["error_mwh"].abs() / rows["demand_mwh"])
    sums = rows.groupby("ba_code").agg(error=("error", "mean"), demand_mwh=("demand_mwh", "mean"), days=("error", "size")).reset_index()
    sums = sums[sums["days"] >= 0.9 * len(days)]
    return sums.nlargest(count, "demand_mwh").merge(operators[["ba_code", "ba_name"]], on="ba_code")


def average_by_month(days):
    """Average daily error for each month, with the number of days behind it."""
    groups = days[["india", "us", "us_published"]].groupby(days.index.to_period("M").to_timestamp().rename("month"))
    return groups.mean().assign(days=groups.size()).reset_index()


def holiday_effect(days):
    """Average error on national holidays and on all other days, for each country."""
    rows = []
    for country, error, holiday in (("India", "india", "india_holiday"), ("US", "us", "us_holiday")):
        is_holiday = days[holiday].notna()
        rows.append((country, "Holidays", days.loc[is_holiday, error].mean(), int(is_holiday.sum())))
        rows.append((country, "Other days", days.loc[~is_holiday, error].mean(), int((~is_holiday).sum())))
    return pd.DataFrame(rows, columns=["country", "kind", "error", "days"])


def last_two_years(days, column):
    """Average error in the last 12 shared months and in the 12 before. None where a year is not full."""
    end = days.index.max()
    middle, start = end - pd.DateOffset(months=12), end - pd.DateOffset(months=24)
    recent, before = days.loc[days.index > middle, column], days.loc[(days.index > start) & (days.index <= middle), column]
    return recent.mean(), before.mean() if days.index.min() <= start + pd.Timedelta(days=1) else None
