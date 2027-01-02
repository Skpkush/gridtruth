"""India and the US: whose day-ahead forecast of the day's electricity is closer?"""

import altair as alt
import pandas as pd
import streamlit as st

from app import metrics
from app.look import (
    AMBER, DEEP_AMBER, DEEP_GRID, DEEP_TEAL, DEEP_TEXT, INK, REPO, SLATE, TEAL, keys, load_or_stop, percent, show, years,
)

NAMES = ["India", "US"]


def day_text(day):
    return f"{day.day} {day:%B %Y}"


def month_lines(months, colors, height, **look):
    """Both countries by month, with one tooltip for the pair."""
    near = alt.selection_point(nearest=True, on="pointerover", encodings=["x"], empty=False)
    base = alt.Chart(months).encode(x=alt.X("month:T", axis=years()))
    lines = [
        base.mark_line(color=color, strokeWidth=2.5).encode(
            y=alt.Y(f"{field}:Q", scale=alt.Scale(domainMin=0), axis=alt.Axis(
                tickCount=5, labelExpr="datum.value == 0 ? '0%' : format(datum.value, '.1%')")))
        for field, color in (("india", colors[0]), ("us", colors[1]))
    ]
    rule = base.mark_rule(color=look.get("text", INK)).encode(
        opacity=alt.condition(near, alt.value(0.8), alt.value(0)),
        tooltip=[alt.Tooltip("month:T", title="Month", format="%b %Y"), alt.Tooltip("india:Q", title="India", format=".1%"),
                 alt.Tooltip("us:Q", title="US", format=".1%"), alt.Tooltip("days:Q", title="Days compared")],
    ).add_params(near)
    show(alt.layer(*lines, rule), height, **look)


def holiday_bars(rows):
    base = alt.Chart(rows).encode(
        y=alt.Y("kind:N", sort=["Holidays", "Other days"], axis=alt.Axis(labelFontSize=14, labelColor=INK)),
        x=alt.X("error:Q", axis=None, scale=alt.Scale(domain=[0, rows["error"].max() * 1.2])),
        tooltip=[alt.Tooltip("country:N", title="Country"), alt.Tooltip("kind:N", title="Days"),
                 alt.Tooltip("error:Q", title="Average miss", format=".1%"), alt.Tooltip("days:Q", title="Number of days")],
    )
    return (
        base.mark_bar(cornerRadiusEnd=3, height=20).encode(
            color=alt.Color("country:N", scale=alt.Scale(domain=NAMES, range=[AMBER, TEAL]), legend=None))
        + base.mark_text(align="left", dx=6, color=INK, fontSize=14, fontWeight=600).encode(text=alt.Text("error:Q", format=".1%"))
    )


def miss_bars(rows):
    """Horizontal bars, smallest first, with names above so long ones fit on a phone."""
    base = alt.Chart(rows.sort_values("error")).encode(
        y=alt.Y("name:N", sort=None, axis=None),
        tooltip=[alt.Tooltip("name:N", title="Forecast"), alt.Tooltip("error:Q", title="Average miss", format=".1%")],
    )
    length = alt.X("error:Q", axis=None, scale=alt.Scale(domain=[0, rows["error"].max() * 1.18]))
    return (
        base.mark_bar(cornerRadiusEnd=3, height=12, yOffset=10).encode(x=length, color=alt.Color("color:N", scale=None))
        + base.mark_text(align="left", dx=6, dy=10, color=INK, fontSize=14, fontWeight=600).encode(
            x=length, text=alt.Text("error:Q", format=".1%"))
        + base.mark_text(align="left", dy=-7, color=INK, fontSize=14).encode(x=alt.value(0), text="name:N")
    )


def hardest(days, error, holiday):
    top = days.nlargest(6, error)
    return pd.DataFrame({"Day": [day_text(day) for day in top.index], "Miss": top[error] * 100, "Holiday": top[holiday].fillna("")})


data = load_or_stop()
days = metrics.both_countries(data["countries"])
if days.empty:
    st.error("There are no days that both countries have published yet.")
    st.stop()

india, us = days["india"].mean(), days["us"].mean()
closer = (days["us"] < days["india"]).mean()
months = metrics.average_by_month(days)
months = months[months["days"] >= 15]
first, last = days.index.min(), days.index.max()
largest = metrics.largest_operators(data["daily"], data["operators"], days)

with st.container(key="opening"):
    st.title(f"India's day-ahead forecasts miss by {percent(india)} of the day's electricity. US forecasts miss by {percent(us)}.", anchor=False)
    st.markdown(
        "Every day, both countries predict how much electricity will be used tomorrow. This compares the two national totals on the "
        f"same {len(days):,} days, from {day_text(first)} to {day_text(last)}. The US was closer on {closer:.0%} of them. "
        + (f"But size helps the US. Taken one at a time, its {len(largest)} largest operators miss by "
           f"{percent(largest['error'].min())} to {percent(largest['error'].max())}." if len(largest) > 1 else "")
    )
    keys((DEEP_AMBER, "India"), (DEEP_TEAL, "US"), text="#fff")
    month_lines(months, (DEEP_AMBER, DEEP_TEAL), 340, text=DEEP_TEXT, grid=DEEP_GRID)
    st.caption(
        "Average size of the daily miss, by month, as a share of the day's electricity. India's figure is calculated by its grid operator, "
        "Grid-India. The US figure adds up all ranked operators first, with known reporting faults put right."
    )

with st.container(key="evidence"):
    left, right = st.columns(2, gap="large")
    with left:
        st.header("Size explains much of the gap", anchor=False)
        st.markdown("The US total adds up dozens of operators across four time zones. When one forecasts too high and another too low, "
                    "the misses cancel. A single large US operator has less of that help, so it is a fairer match for India's single national forecast.")
        bars = pd.concat([
            pd.DataFrame({"name": ["India", "US, all operators"], "error": [india, us], "color": [AMBER, TEAL]}),
            largest.rename(columns={"ba_name": "name"})[["name", "error"]].assign(color=SLATE),
        ])
        show(miss_bars(bars), 44 * len(bars))
        st.caption("Average daily miss as a share of the day's electricity, on the same days.")
    with right:
        st.header("What India does not publish", anchor=False)
        shortage = days["shortage"].mean()
        st.markdown(
            "- **The forecast itself.** Grid-India calculates its own error and prints only the result, so nobody outside can check it.\n"
            "- **The direction.** The error has no plus or minus sign, so we cannot say if India forecasts too high or too low.\n"
            "- **Demand lost to power cuts.** India counts electricity supplied, not wanted. "
            + (f"The shortage it reports is small, at {shortage:.2%} of demand on an average day." if pd.notna(shortage)
               else "No shortage figure is available for these days.")
        )

with st.container(key="change"):
    st.header("Is either country improving?", anchor=False)
    for column, name, field in zip(st.columns(2, gap="large"), NAMES, ("india", "us"), strict=True):
        recent, before = metrics.last_two_years(days, field)
        with column:
            st.metric(f"{name}, last 12 months", percent(recent))
            if before is not None:
                st.caption(f"{percent(before)} in the 12 months before.")
    st.caption(f"12 months to {day_text(last)}, the last day both countries have. Grid-India can publish its error weeks late.")

with st.container(key="lookup"):
    st.header("Holidays", anchor=False)
    effect = metrics.holiday_effect(days)
    for column, name in zip(st.columns(2, gap="large"), NAMES, strict=True):
        with column:
            st.subheader(name, anchor=False)
            rows = effect[effect["country"] == name]
            if rows["error"].notna().all():
                show(holiday_bars(rows), 90)
            st.caption(f"Average miss on {rows['days'].iloc[0]} national holidays and {rows['days'].iloc[1]:,} other days.")

with st.container(key="compare"):
    st.header("The hardest days", anchor=False)
    for column, name, error, holiday in zip(
        st.columns(2, gap="large"), NAMES, ("india", "us"), ("india_holiday", "us_holiday"), strict=True):
        with column:
            st.subheader(name, anchor=False)
            st.dataframe(hardest(days, error, holiday), hide_index=True, width="stretch",
                         column_config={"Miss": st.column_config.NumberColumn("Miss", format="%.1f%%")})

with st.expander("How this is measured"):
    st.markdown(
        "- **Miss** is the size of the difference between the day's electricity and the forecast made the day before, divided by the day's electricity. "
        "Each day counts once, and the average is taken over days.\n"
        f"- **US, as published.** Without putting reporting faults right, the US figure is {percent(days['us_published'].mean())}. "
        f"[The faults and the evidence]({REPO}/blob/main/docs/decisions/005-reporting-faults.md).\n"
        "- **Days left out** are those where India published no readable error, or where large US operators are missing. That includes most US clock-change days.\n"
        "- **Holidays** are Republic Day, Holi, Independence Day, Gandhi's birthday and Diwali in India, and New Year's Day, Memorial Day, "
        "Independence Day, Labor Day, Thanksgiving and Christmas Day in the US.\n"
        "- **Rounding.** Grid-India prints its error to one decimal place."
    )
st.caption(
    f"Sources: [Grid Controller of India](https://grid-india.in/en/operations/demand-forecast-error-daily), and the US Energy Information "
    f"Administration, Form EIA-930. [Code and method]({REPO}). Not affiliated with either."
)
