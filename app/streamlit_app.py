"""GridTruth web page. Run from the project folder: streamlit run app/streamlit_app.py"""

import logging
import os
import sys
from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st

sys.path.insert(0, str(Path(__file__).parent.parent))
from app import metrics, source  # noqa: E402

# A local export wins. Online there is none, so the page downloads the published files.
LOCAL = Path(os.environ.get("GRIDTRUTH_DATA", Path(__file__).parent / "data"))
BLUE, ORANGE, MUTED = "#257de0", "#f47230", "#666666"
REPO = "https://github.com/Skpkush/gridtruth"
WITHOUT = "Without Southwest Power Pool and California"

st.set_page_config(page_title="GridTruth: how wrong are US grid forecasts?", page_icon="⚡", layout="wide")


@st.cache_data(ttl=3600, show_spinner="Loading the latest figures")
def load(folder):
    return metrics.load(folder) if folder else source.fetch()


def style(chart, height):
    return (
        chart.properties(height=height)
        .configure_view(stroke=None)
        .configure_axis(labelColor=MUTED, titleColor=MUTED, gridColor="#e8e8e8", domain=False, ticks=False,
                        labelFontSize=12, labelLimit=230)
    )


def line(rows, height=300):
    chart = alt.Chart(rows).mark_line(color=BLUE, strokeWidth=2, point=alt.OverlayMarkDef(size=60, opacity=0)).encode(
        x=alt.X("month:T", title=None, axis=alt.Axis(format="%Y", tickCount="year", grid=False)),
        y=alt.Y("miss:Q", title=None, scale=alt.Scale(zero=False), axis=alt.Axis(format=".1%", tickCount=5)),
        tooltip=[alt.Tooltip("month:T", title="Month", format="%b %Y"), alt.Tooltip("miss:Q", title="Miss", format=".1%")],
    )
    if "series" in rows:
        chart = chart.encode(color=alt.Color(
            "series:N", scale=alt.Scale(domain=["As published", WITHOUT], range=[ORANGE, BLUE]),
            legend=alt.Legend(title=None, orient="top", labelLimit=400, columns=1)))
    st.altair_chart(style(chart, height), width="stretch")


def bars(rows, value, label, limit=None):
    """Horizontal bars, largest first, with the value printed at the end. For values above zero."""
    rows = rows.sort_values(value, ascending=False)
    rows = rows.head(limit) if limit else rows
    base = alt.Chart(rows).encode(
        y=alt.Y("ba_name:N", sort=None, axis=None),
        tooltip=[alt.Tooltip("ba_name:N", title="Operator"), alt.Tooltip(f"{value}:Q", title=label, format=".1%")],
    )
    # Names sit above the bars, so long ones do not squeeze the bars on a phone.
    length = alt.X(f"{value}:Q", axis=None, scale=alt.Scale(domain=[0, rows[value].max() * 1.18]))
    chart = (
        base.mark_bar(color=BLUE, cornerRadiusEnd=4, height=14, yOffset=9).encode(x=length)
        + base.mark_text(align="left", dx=5, dy=9, color="#191919", fontSize=12).encode(
            x=length, text=alt.Text(f"{value}:Q", format=".1%"))
        + base.mark_text(align="left", dy=-7, color=MUTED, fontSize=12).encode(x=alt.value(0), text="ba_name:N")
    )
    st.altair_chart(style(chart, 40 * len(rows)), width="stretch")


def percent(value, sign=False):
    return "No data" if value is None or pd.isna(value) else f"{value:+.1%}" if sign else f"{value:.1%}"


try:
    data = load(str(LOCAL) if LOCAL.exists() else None)
except Exception:
    logging.exception("could not load data")
    st.error("The figures could not be loaded. Please try again in a few minutes.")
    st.stop()

operators, daily = data["operators"], data["daily"]
names = operators.set_index("ba_code")["ba_name"]
ranked = metrics.ranked_codes(operators)
ranked_daily = daily[daily["ba_code"].isin(ranked)]
day = metrics.latest_day(daily)
year = metrics.last_12_months(ranked_daily, day)
weather = data["weather"].merge(operators, on="ba_code")
typical_weather = weather.loc[weather["ba_code"].isin(ranked), "explained_share"].median()
revised = metrics.revisions(daily)
revision_rate = revised["hours_revised"].sum() / revised["hours_tracked"].sum() if len(revised) else None

st.title(f"US grid operators' demand forecasts missed by {percent(metrics.miss(year))} over the last 12 months")
st.markdown(
    "Every day, grid operators predict how much electricity people will use tomorrow. "
    "This page compares those predictions with what was actually used."
)

for column, (label, value, note) in zip(st.columns(4), [
    ("Average miss", percent(metrics.miss(year)), "Size of the error as a share of demand, last 12 months."),
    ("Lean", percent(metrics.lean(year), sign=True), "Above zero, demand beat the forecast. Near zero, highs and lows cancel out."),
    ("Explained by weather", percent(typical_weather), "Typical operator. Share of the error that a wrong temperature forecast accounts for."),
    ("Later revised (early count)", percent(revision_rate), "Hours whose published demand changed afterwards. Tracking began on 22 December 2026, so this will move."),
], strict=True):
    column.metric(label, value, help=note)

left, right = st.columns(2, gap="large")
with left:
    st.subheader("How big is the miss?")
    shown = ranked_daily[ranked_daily["local_date"] <= day]
    published = metrics.miss_by_month(shown).assign(series="As published")
    without = metrics.miss_by_month(shown[~shown["ba_code"].isin(["SWPP", "CISO"])]).assign(series=WITHOUT)
    st.caption("Error as a share of demand, by month. The scale does not start at zero, and the latest month is not finished.")
    line(pd.concat([published, without]))
    st.caption(
        "Two operators explain most of the rise since 2024. Southwest Power Pool's forecast jumped in May 2025 while demand "
        f"did not, and California's miss follows its battery charging. Both look like reporting differences. [See why]({REPO}/blob/main/docs/case-study.md)."
    )
with right:
    st.subheader(f"Largest misses on {day:%d %B %Y}".replace(" 0", " "))
    st.caption("Error as a share of demand on the latest complete day.")
    on_day = metrics.miss_by(ranked_daily[ranked_daily["local_date"] == day], "ba_code")
    bars(on_day.merge(operators, on="ba_code"), "miss", "Miss", limit=5)

st.divider()
st.header("Look up an operator")
compared = daily.groupby("ba_code")["demand_mwh"].sum()
options = sorted(compared[compared > 0].index, key=lambda code: names[code])
default = options.index("ERCO") if "ERCO" in options else 0
code = st.selectbox("Operator", options, index=default, format_func=lambda c: f"{names[c]} ({c})")
group = operators.set_index("ba_code").loc[code, "ranking_group"]
if group == "not_comparable":
    st.warning("The US Energy Information Administration (EIA) says this operator's forecast and demand do not cover the same thing, so it is not ranked.")
elif group == "check_first":
    st.warning("This operator's error looks like a reporting difference rather than a poor forecast, so it is not ranked.")

own = daily[(daily["ba_code"] == code) & (daily["local_date"] <= day)]
own_year = metrics.last_12_months(own, day)
own_weather = weather.loc[weather["ba_code"] == code, "explained_share"]
own_revised = revised.loc[revised["ba_code"] == code, "rate"]
for column, (label, value) in zip(st.columns(4), [
    ("Average miss, 12 months", percent(metrics.miss(own_year))),
    ("Lean, 12 months", percent(metrics.lean(own_year), sign=True)),
    ("Explained by weather", percent(own_weather.iloc[0] if len(own_weather) else None)),
    ("Later revised", percent(own_revised.iloc[0] if len(own_revised) else None)),
], strict=True):
    column.metric(label, value)

recent = data["recent"][data["recent"]["ba_code"] == code]
if len(recent):
    st.subheader("Demand against the forecast, last ten days")
    st.caption("Megawatt-hours each hour. Times are UTC.")
    long = recent.rename(columns={"demand_mwh": "Actual", "forecast_mwh": "Forecast"}).melt(
        ["period_utc"], ["Actual", "Forecast"], "series", "mwh")
    chart = alt.Chart(long).mark_line(strokeWidth=2).encode(
        x=alt.X("period_utc:T", title=None, scale=alt.Scale(type="utc"), axis=alt.Axis(format="%d %b", tickCount="day", grid=False)),
        y=alt.Y("mwh:Q", title=None, scale=alt.Scale(zero=False), axis=alt.Axis(format=",.0f", tickCount=5)),
        color=alt.Color("series:N", title=None, scale=alt.Scale(domain=["Actual", "Forecast"], range=[BLUE, ORANGE]),
                        legend=alt.Legend(orient="top")),
        strokeDash=alt.StrokeDash("series:N", scale=alt.Scale(domain=["Actual", "Forecast"], range=[[1, 0], [5, 3]]), legend=None),
        tooltip=[alt.Tooltip("series:N", title=" "), alt.Tooltip("utcyearmonthdatehours(period_utc):T", title="Hour ending, UTC", format="%d %b %H:%M"),
                 alt.Tooltip("mwh:Q", title="MWh", format=",.0f")],
    )
    st.altair_chart(style(chart, 280), width="stretch")

left, right = st.columns(2, gap="large")
with left:
    st.subheader("Miss by month")
    st.caption("Error as a share of demand. The scale does not start at zero.")
    line(metrics.miss_by_month(own), 260)
with right:
    st.subheader("Miss by hour of day")
    st.caption("Error as a share of demand, local time, all years.")
    by_hour = metrics.miss_by(data["hour_of_day"][data["hour_of_day"]["ba_code"] == code], "local_hour")
    chart = alt.Chart(by_hour).mark_bar(color=BLUE, cornerRadiusEnd=4).encode(
        x=alt.X("local_hour:O", title=None, axis=alt.Axis(labelAngle=0, values=list(range(0, 24, 3)), labelExpr="datum.value + ':00'")),
        y=alt.Y("miss:Q", title=None, axis=alt.Axis(format=".0%", tickCount=4)),
        tooltip=[alt.Tooltip("local_hour:O", title="Hour"), alt.Tooltip("miss:Q", title="Miss", format=".1%"),
                 alt.Tooltip("lean:Q", title="Lean", format="+.1%")],
    )
    st.altair_chart(style(chart, 260), width="stretch")

st.divider()
left, right = st.columns(2, gap="large")
with left:
    st.header("Does the weather explain it?")
    st.markdown(
        f"Mostly not. For a typical operator, a wrong temperature forecast accounts for only **{percent(typical_weather)}** "
        "of the error. These ten operators have the highest shares."
    )
    bars(weather[weather["ba_code"].isin(ranked)], "explained_share", "Explained by weather", limit=10)
    st.caption(
        "Each year is scored with patterns learned only from earlier years. This tests one weather model's temperature, "
        "not humidity, wind or cloud. The rest is not proof of any one cause."
    )
with right:
    st.header("Do the numbers change later?")
    if len(revised):
        st.markdown(
            f"**{percent(revision_rate)}** of the {revised['hours_tracked'].sum():,} hours tracked so far were changed after "
            "they were first published. These ten operators revised most often."
        )
        bars(revised.merge(operators, on="ba_code"), "rate", "Later revised", limit=10)
    st.caption("Tracking began on 22 December 2026, so these rates rest on little data and will move.")

st.divider()
with st.expander("All operators in one table"):
    table = metrics.miss_by(metrics.last_12_months(daily, day), "ba_code").merge(operators, on="ba_code")
    table = table.merge(weather[["ba_code", "explained_share"]], on="ba_code", how="left").merge(
        revised[["ba_code", "rate"]], on="ba_code", how="left").sort_values("miss", ascending=False)
    table["ranking_group"] = table["ranking_group"].map(
        {"ranked": "Yes", "check_first": "No, needs checking", "not_comparable": "No, not comparable"})
    shares = ["miss", "lean", "explained_share", "rate"]
    table[shares] = table[shares] * 100
    st.dataframe(
        table[["ba_name", "ba_code", "region_name", "ranking_group", "miss", "lean", "explained_share", "rate"]],
        hide_index=True, width="stretch",
        column_config={"ba_name": "Operator", "ba_code": "Code", "region_name": "Region", "ranking_group": "Ranked?",
                       "miss": st.column_config.NumberColumn("Average miss, 12 months", format="%.1f%%"),
                       "lean": st.column_config.NumberColumn("Lean, 12 months", format="%.1f%%"),
                       "explained_share": st.column_config.NumberColumn("Explained by weather", format="%.1f%%"),
                       "rate": st.column_config.NumberColumn("Later revised", format="%.1f%%")},
    )
with st.expander("How this is measured"):
    st.markdown(
        "- **Error** is actual demand minus the forecast made the day before.\n"
        "- **Average miss** adds up the size of every hourly error and divides by total demand, so large operators count for more.\n"
        "- **Ranked operators** are those whose forecast and demand cover the same thing. National figures use only these.\n"
        "- **Explained by weather** compares the error with how far the temperature forecast was off. Below zero means the pattern "
        "from earlier years did not carry over. The share is of the error's variance.\n"
        "- **Later revised** counts hours first captured within 48 hours whose demand changed afterwards. Changes after 35 days are not seen."
    )
st.caption(
    f"Data to {day:%d %B %Y}. Source: US Energy Information Administration, Form EIA-930, and "
    f"[Open-Meteo](https://open-meteo.com/) (CC BY 4.0). [Code and method]({REPO}). Not affiliated with EIA."
)
