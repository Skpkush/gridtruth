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
REPO = "https://github.com/Skpkush/gridtruth"

# Amber is what happened, teal is the forecast or the comparison, and slate is a size with no direction.
AMBER, TEAL, SLATE, INK, MUTED, GRID = "#d9730d", "#00829b", "#45707c", "#12282e", "#566b71", "#dfe8ea"
DEEP, DEEP_AMBER, DEEP_TEAL, DEEP_TEXT, DEEP_GRID = "#0f3b46", "#d8841a", "#2fa3b3", "#c4d8dc", "#285460"

st.set_page_config(page_title="GridTruth: how wrong are US grid forecasts?", page_icon="⚡", layout="wide")
st.html(f"""<style>
[data-testid="stMainBlockContainer"] {{ max-width: 1180px; padding-top: 3.75rem; }}
[data-testid="stHeader"] {{ background: {DEEP}; }}
[data-testid="stHeader"] * {{ color: #fff; }}
/* The opening runs the full width of the window without causing sideways scrolling. */
.st-key-opening {{ background: {DEEP}; box-shadow: 0 0 0 100vmax {DEEP}; clip-path: inset(0 -100vmax);
  padding: 2.5rem 0 2rem; margin-bottom: 1.5rem; }}
.st-key-opening h1, .st-key-opening p, .st-key-opening a {{ color: #fff; }}
.st-key-opening h1 {{ font-size: clamp(2.1rem, 4.6vw, 3.6rem); line-height: 1.08; letter-spacing: -0.015em;
  max-width: 21ch; text-wrap: balance; }}
.st-key-opening p {{ font-size: 1.125rem; max-width: 62ch; }}
.st-key-opening [data-testid="stCaptionContainer"] {{ opacity: 1; }}
.st-key-opening [data-testid="stCaptionContainer"] p {{ font-size: 0.95rem; color: {DEEP_TEXT}; }}
[data-testid="stCaptionContainer"] {{ opacity: 1; color: {MUTED}; }}
[data-testid="stCaptionContainer"] p {{ font-size: 0.95rem; max-width: 75ch; }}
[data-testid="stMetricValue"] {{ font-weight: 600; font-size: 2.6rem; line-height: 1.1; }}
.st-key-evidence, .st-key-lookup, .st-key-compare {{ margin-top: 3rem; }}
@media (max-width: 640px) {{ .st-key-figures [data-testid="stColumn"] {{ min-width: calc(50% - 1rem); flex: 1 1 calc(50% - 1rem); }}
  .st-key-figures [data-testid="stMetricValue"] {{ font-size: 2rem; }} }}
.swatch {{ display: inline-block; width: 1.1em; height: 0.7em; margin-right: 0.4em; border-radius: 2px; }}
.keys {{ display: flex; flex-wrap: wrap; gap: 0.35rem 1.5rem; font-size: 1rem; }}
</style>""")


@st.cache_data(ttl=3600, show_spinner="Loading the latest figures")
def load(folder):
    return metrics.load(folder) if folder else source.fetch()


def percent(value, sign=False):
    return "No data" if value is None or pd.isna(value) else f"{value:+.1%}" if sign else f"{value:.1%}"


def keys(*pairs, text=INK):
    """A colour key that wraps on a phone, unlike one drawn inside the chart."""
    items = "".join(f'<span><span class="swatch" style="background:{color}"></span>{label}</span>' for color, label in pairs)
    st.html(f'<div class="keys" style="color:{text}">{items}</div>')


def show(chart, height, text=MUTED, grid=GRID):
    chart = (
        chart.properties(height=height, background="transparent")
        .configure(font="Barlow, sans-serif")
        .configure_view(stroke=None)
        .configure_axis(labelColor=text, gridColor=grid, domain=False, ticks=False, labelFontSize=13, labelPadding=6, title=None)
    )
    st.altair_chart(chart, width="stretch", theme=None)


def gap(rows, x, top, bottom, colors, names, digits, x_title, x_format, height, x_axis, utc=False, note=None, **look):
    """Two lines with the space between them shaded. The space is the point of the chart."""
    low, high = rows[[top, bottom]].min().min(), rows[[top, bottom]].max().max()
    pad = max((high - low) * 0.08, high * 0.01)
    scale = alt.Scale(domain=[low - pad, high + pad * (3 if note else 1)], nice=False, zero=False)
    time = alt.X(f"{x}:T", axis=x_axis, scale=alt.Scale(type="utc") if utc else alt.Undefined)
    base = alt.Chart(rows).encode(x=time)
    y = alt.Y(f"{top}:Q", scale=scale, axis=alt.Axis(format=digits, tickCount=5))
    near = alt.selection_point(nearest=True, on="pointerover", encodings=["x"], empty=False)
    stamp = f"utcyearmonthdatehours({x}):T" if utc else f"{x}:T"
    layers = [
        base.mark_area(color=colors[0], opacity=0.3).encode(y=y, y2=f"{bottom}:Q"),
        base.mark_line(color=colors[1], strokeWidth=2.25).encode(y=alt.Y(f"{bottom}:Q", scale=scale)),
        base.mark_line(color=colors[0], strokeWidth=2.25).encode(y=y),
        base.mark_rule(color=look.get("text", MUTED)).encode(
            opacity=alt.condition(near, alt.value(0.8), alt.value(0)),
            tooltip=[alt.Tooltip(stamp, title=x_title, format=x_format),
                     alt.Tooltip(f"{top}:Q", title=names[0], format=digits), alt.Tooltip(f"{bottom}:Q", title=names[1], format=digits)],
        ).add_params(near),
    ]
    if note:
        mark = alt.Chart(pd.DataFrame({x: [pd.Timestamp(note[0])]})).encode(x=f"{x}:T")
        layers += [
            mark.mark_rule(color="#fff", strokeDash=[3, 3], opacity=0.7),
            mark.mark_text(color="#fff", fontSize=14, align="right", baseline="top", dx=-8, lineHeight=17, text=note[1]).encode(y=alt.value(2)),
        ]
    show(alt.layer(*layers), height, **look)


def bars(rows, value, label, limit):
    """Horizontal bars, largest first, with the value printed at the end. For values above zero."""
    rows = rows.sort_values(value, ascending=False).head(limit)
    base = alt.Chart(rows).encode(
        y=alt.Y("ba_name:N", sort=None, axis=None),
        tooltip=[alt.Tooltip("ba_name:N", title="Operator"), alt.Tooltip(f"{value}:Q", title=label, format=".1%")],
    )
    # Names sit above the bars, so long ones do not squeeze the bars on a phone.
    length = alt.X(f"{value}:Q", axis=None, scale=alt.Scale(domain=[0, rows[value].max() * 1.18]))
    show(
        base.mark_bar(color=SLATE, cornerRadiusEnd=3, height=12, yOffset=10).encode(x=length)
        + base.mark_text(align="left", dx=6, dy=10, color=INK, fontSize=14, fontWeight=600).encode(
            x=length, text=alt.Text(f"{value}:Q", format=".1%"))
        + base.mark_text(align="left", dy=-7, color=INK, fontSize=14).encode(x=alt.value(0), text="ba_name:N"),
        44 * len(rows),
    )


def lean_bars(rows, x, tooltip):
    """Bars above and below zero: amber where demand was higher, teal where the forecast was."""
    show(
        alt.Chart(rows).mark_bar(cornerRadiusEnd=2).encode(
            x=x, y=alt.Y("lean:Q", axis=alt.Axis(tickCount=5, labelExpr="datum.value == 0 ? '0%' : format(datum.value, '+.0%')")),
            color=alt.condition("datum.lean > 0", alt.value(AMBER), alt.value(TEAL)),
            tooltip=[tooltip, alt.Tooltip("lean:Q", title="Demand against forecast", format="+.1%")],
        ), 240,
    )


def two_lines(rows, first, second, colors, names, digits):
    """Two series by local hour. Drawn as lines because the shape across the day is the point."""
    x = hours()
    base = alt.Chart(rows).encode(x=x, tooltip=[
        alt.Tooltip("local_hour:O", title="Hour"), alt.Tooltip(f"{first}:Q", title=names[0], format=digits),
        alt.Tooltip(f"{second}:Q", title=names[1], format=digits)])
    layers = [base.mark_line(color=color, strokeWidth=2.5, point=alt.OverlayMarkDef(size=45, color=color)).encode(
        y=alt.Y(f"{field}:Q", scale=alt.Scale(zero=False), axis=alt.Axis(
            tickCount=5, labelExpr=f"datum.value == 0 ? '0%' : format(datum.value, '{digits}')")))
        for field, color in ((first, colors[0]), (second, colors[1]))]
    show(alt.layer(*layers), 260)


def hours(field="local_hour"):
    return alt.X(f"{field}:O", axis=alt.Axis(labelAngle=0, values=list(range(0, 24, 6)), labelExpr="datum.value + ':00'", grid=False))


def years():
    return alt.Axis(format="%Y", tickCount="year", grid=False)


try:
    data = load(str(LOCAL) if LOCAL.exists() else None)
except Exception:
    logging.exception("could not load data")
    st.error("The figures could not be loaded. Please try again in a few minutes.")
    st.stop()

operators, daily, by_hour = data["operators"], data["daily"], data["hour_of_day"]
names = operators.set_index("ba_code")["ba_name"]
ranked = metrics.ranked_codes(operators)
day = metrics.latest_day(daily)
shown = daily[daily["local_date"] <= day]
ranked_daily = shown[shown["ba_code"].isin(ranked)]
fixed_daily = metrics.corrected(ranked_daily)
year = metrics.last_12_months(ranked_daily, day)
fixed_year = metrics.last_12_months(fixed_daily, day)
faults = data["faults"]
weather = data["weather"].merge(operators, on="ba_code")
typical_weather = weather.loc[weather["ba_code"].isin(ranked), "explained_share"].median()
revised = metrics.revisions(daily)
revision_rate = revised["hours_revised"].sum() / revised["hours_tracked"].sum() if len(revised) else None
day_name = f"{day.day} {day:%B %Y}"

with st.container(key="opening"):
    st.title(
        f"Published US grid forecasts missed demand by {percent(metrics.miss(year))}. "
        f"Fix the reporting faults and it is {percent(metrics.miss(fixed_year))}.",
        anchor=False,
    )
    st.markdown(
        "Every day, grid operators predict how much electricity people will use tomorrow. The published miss has grown since 2024. "
        "The shaded gap is the part that comes from faults in the published numbers. Without them, the miss has barely moved."
    )
    keys((DEEP_AMBER, "As published"), (DEEP_TEAL, "Known faults put right"), text="#fff")
    months = metrics.miss_by_month(ranked_daily)[["month", "miss"]].merge(
        metrics.miss_by_month(fixed_daily)[["month", "miss"]], on="month", suffixes=("_all", "_fixed"))
    gap(months, "month", "miss_all", "miss_fixed", (DEEP_AMBER, DEEP_TEAL), ("As published", "Faults put right"), ".1%",
        "Month", "%b %Y", 340, years(), note=("2025-05-01", ["Southwest Power Pool's", "forecast jumps, May 2025"]),
        text=DEEP_TEXT, grid=DEEP_GRID)
    st.caption(
        "Size of the error as a share of demand, by month. The scale does not start at zero. California is corrected. Southwest Power Pool "
        f"is left out from 7 May 2025, because no fair comparison is left. The headline covers the 12 months to {day_name}."
    )

for column, (label, value, note) in zip(st.columns(3, gap="large"), [
    ("Explained by weather", percent(typical_weather), "of the error at a typical operator comes from a wrong temperature forecast."),
    ("Lean", percent(metrics.lean(year), sign=True), "Highs and lows almost cancel out nationally. Above zero, demand beat the forecast."),
    ("Later revised (early count)", percent(revision_rate), "of tracked hours changed after they were published. Tracking began on 22 December 2026, so this will move."),
], strict=True):
    with column:
        st.metric(label, value)
        st.caption(note)

spp = metrics.miss_by_month(ranked_daily[ranked_daily["ba_code"] == "SWPP"])
latest_year = by_hour["year"].max()


def one_day(rows, code):
    return metrics.miss_by(rows[(rows["ba_code"] == code) & (rows["year"] == latest_year)], "local_hour")


california = one_day(by_hour, "CISO").merge(
    one_day(data["corrected_hour_of_day"], "CISO"), on="local_hour", suffixes=("_published", "_fixed"))
pjm = by_hour[(by_hour["ba_code"] == "PJM") & (by_hour["year"] == latest_year)]
pjm = pjm.assign(demand=pjm["demand_mwh"] / pjm["demand_mwh"].sum() * 24,
                 forecast=(pjm["demand_mwh"] - pjm["error_mwh"]) / (pjm["demand_mwh"] - pjm["error_mwh"]).sum() * 24)
if len(spp) and len(california):
    with st.container(key="evidence"):
        st.header("What is wrong in the published numbers", anchor=False)
        st.markdown("The chart above corrects California and leaves out Southwest Power Pool, because both were checked against the operator's own data. "
                    f"[Read the case study]({REPO}/blob/main/docs/case-study.md)")
        left, right = st.columns(2, gap="large")
        with left:
            st.subheader("California counts battery charging on one side only", anchor=False)
            st.markdown("Its demand includes batteries charging around midday. Its forecast does not. "
                        "Demand was also published an hour late from June 2022 to December 2025.")
            keys((AMBER, "As published"), (TEAL, "Corrected"))
            two_lines(california, "lean_published", "lean_fixed", (AMBER, TEAL), ("As published", "Corrected"), "+.0%")
            st.caption(f"Demand above the forecast, by local hour, {latest_year}. Checked against the California operator's own load and battery data.")
        with right:
            st.subheader("Southwest Power Pool's forecast jumped overnight", anchor=False)
            st.markdown("On 7 May 2025 the published forecast rose about 12% while demand barely moved. "
                        "It stopped matching the operator's own forecast that day.")
            keys((AMBER, "Demand was higher"), (TEAL, "Forecast was higher"))
            lean_bars(spp, alt.X("yearmonth(month):T", axis=years()), alt.Tooltip("month:T", title="Month", format="%b %Y"))
            st.caption("Demand against forecast, by month. The comparison with the operator's own forecast is by "
                       "[grid-forecast-audit](https://github.com/jinnn11/grid-forecast-audit), for 2025.")
        if len(pjm):
            st.subheader("PJM's forecast looks stamped an hour early", anchor=False)
            st.markdown("PJM is the largest US operator. Its published forecast rises and falls about an hour before demand does, "
                        "in every year since 2022. Move it one hour and the miss drops by about a third. The operator has not confirmed this, "
                        "so it is not corrected here. Associated Electric Cooperative shows the opposite, a forecast an hour late, since 1 September 2026.")
            keys((AMBER, "Demand"), (TEAL, "Forecast"))
            two_lines(pjm, "demand", "forecast", (AMBER, TEAL), ("Demand", "Forecast"), ".0%")
            st.caption(f"Average day, {latest_year}, local time. 100% is the average hour of each series.")

with st.container(key="lookup"):
    st.header("Look up an operator", anchor=False)
    compared = daily.groupby("ba_code")["demand_mwh"].sum()
    options = sorted(compared[compared > 0].index, key=lambda code: names[code])
    default = options.index("ERCO") if "ERCO" in options else 0
    code = st.selectbox("Operator", options, index=default, format_func=lambda c: f"{names[c]} ({c})", width=520)
    group = operators.set_index("ba_code").loc[code, "ranking_group"]
    if group == "not_comparable":
        st.warning("The US Energy Information Administration (EIA) says this operator's forecast and demand do not cover the same thing, so it is not ranked.")
    elif group == "check_first":
        st.warning("This operator's error looks like a reporting difference rather than a poor forecast, so it is not ranked.")

    own = shown[shown["ba_code"] == code]
    known = faults[faults["ba_code"] == code]
    if len(known):
        fixed = metrics.miss(metrics.last_12_months(metrics.corrected(own), day))
        end = (f"With this put right, the 12-month miss is {percent(fixed)}." if known["is_applied"].any() and fixed is not None
               else "No fair comparison is left, so this operator is not in the corrected national figure." if known["is_applied"].any()
               else "This is not confirmed, so nothing is corrected.")
        st.info("Known fault in the published numbers. " + " ".join(known["note"].drop_duplicates()) + " " + end)

    own_year = metrics.last_12_months(own, day)
    own_weather = weather.loc[weather["ba_code"] == code, "explained_share"]
    own_revised = revised.loc[revised["ba_code"] == code, "rate"]
    st.caption("These figures and charts use the numbers as published.")
    figures = st.container(key="figures")
    for column, (label, value) in zip(figures.columns(4), [
        ("Average miss, 12 months", percent(metrics.miss(own_year))),
        ("Lean, 12 months", percent(metrics.lean(own_year), sign=True)),
        ("Explained by weather", percent(own_weather.iloc[0] if len(own_weather) else None)),
        ("Later revised (early count)", percent(own_revised.iloc[0] if len(own_revised) else None)),
    ], strict=True):
        column.metric(label, value)

    recent = data["recent"][data["recent"]["ba_code"] == code]
    if len(recent):
        st.subheader("Demand against the forecast, last ten days", anchor=False)
        keys((AMBER, "Actual demand"), (TEAL, "Forecast"))
        gap(recent, "period_utc", "demand_mwh", "forecast_mwh", (AMBER, TEAL), ("Actual, MWh", "Forecast, MWh"), ",.0f",
            "Hour ending, UTC", "%d %b %H:%M", 300, alt.Axis(format="%d %b", tickCount="day", grid=False, labelOverlap=True), utc=True)
        st.caption("Megawatt-hours each hour, in UTC. The scale does not start at zero.")

    left, right = st.columns(2, gap="large")
    with left:
        st.subheader("Miss by month", anchor=False)
        show(alt.Chart(metrics.miss_by_month(own)).mark_line(
            color=SLATE, strokeWidth=2.25, point=alt.OverlayMarkDef(size=70, opacity=0)).encode(
            x=alt.X("month:T", axis=years()),
            y=alt.Y("miss:Q", scale=alt.Scale(zero=False), axis=alt.Axis(format=".1%", tickCount=5)),
            tooltip=[alt.Tooltip("month:T", title="Month", format="%b %Y"), alt.Tooltip("miss:Q", title="Miss", format=".1%")]), 240)
        st.caption("Error as a share of demand. The scale does not start at zero.")
    with right:
        st.subheader("Miss by hour of day", anchor=False)
        show(alt.Chart(metrics.miss_by(by_hour[by_hour["ba_code"] == code], "local_hour")).mark_bar(
            color=SLATE, cornerRadiusEnd=2).encode(
            x=hours(), y=alt.Y("miss:Q", axis=alt.Axis(format=".1%", tickCount=4)),
            tooltip=[alt.Tooltip("local_hour:O", title="Hour"), alt.Tooltip("miss:Q", title="Miss", format=".1%"),
                     alt.Tooltip("lean:Q", title="Lean", format="+.1%")]), 240)
        st.caption("Error as a share of demand, local time, all years.")

with st.container(key="compare"):
    st.header("Compare operators", anchor=False)
    latest, by_weather, by_revision, everyone = st.tabs(["Largest misses", "Weather", "Revisions", "All operators"])
    with latest:
        st.markdown(f"The largest misses on {day_name}, the latest complete day. One day can look very different from the next.")
        on_day = metrics.miss_by(ranked_daily[ranked_daily["local_date"] == day], "ba_code")
        bars(on_day.merge(operators, on="ba_code"), "miss", "Miss", 8)
    with by_weather:
        st.markdown(f"A wrong temperature forecast accounts for **{percent(typical_weather)}** of the error at a typical operator. These eight have the highest shares.")
        bars(weather[weather["ba_code"].isin(ranked)], "explained_share", "Explained by weather", 8)
        st.caption("Each year is scored with patterns learned only from earlier years. This tests one weather model's temperature, "
                   "not humidity, wind or cloud. The rest is not proof of any one cause.")
    with by_revision:
        if len(revised):
            st.markdown(f"**{percent(revision_rate)}** of the {revised['hours_tracked'].sum():,} hours tracked so far changed after they were first published. These eight operators revised most often.")
            bars(revised.merge(operators, on="ba_code"), "rate", "Later revised", 8)
        st.caption("Tracking began on 22 December 2026, so these rates rest on little data and will move.")
    with everyone:
        table = metrics.miss_by(metrics.last_12_months(daily, day), "ba_code").merge(operators, on="ba_code")
        table = table.merge(weather[["ba_code", "explained_share"]], on="ba_code", how="left").merge(
            revised[["ba_code", "rate"]], on="ba_code", how="left").sort_values("miss", ascending=False)
        table["ranking_group"] = table["ranking_group"].map(
            {"ranked": "Yes", "check_first": "No, needs checking", "not_comparable": "No, not comparable"})
        fixed = metrics.miss_by(metrics.last_12_months(metrics.corrected(daily), day), "ba_code")
        table = table.merge(fixed[["ba_code", "miss"]].rename(columns={"miss": "fixed"}), on="ba_code", how="left")
        shares = ["miss", "fixed", "lean", "explained_share", "rate"]
        table[shares] = table[shares] * 100
        st.dataframe(
            table[["ba_name", "miss", "fixed", "lean", "explained_share", "rate", "ranking_group", "region_name", "ba_code"]],
            hide_index=True, width="stretch", height=460,
            column_config={"ba_name": "Operator", "ba_code": "Code", "region_name": "Region", "ranking_group": "Ranked?",
                           "miss": st.column_config.NumberColumn("Average miss, 12 months", format="%.1f%%"),
                           "fixed": st.column_config.NumberColumn("Miss with faults put right", format="%.1f%%"),
                           "lean": st.column_config.NumberColumn("Lean, 12 months", format="%.1f%%"),
                           "explained_share": st.column_config.NumberColumn("Explained by weather", format="%.1f%%"),
                           "rate": st.column_config.NumberColumn("Later revised", format="%.1f%%")},
        )

with st.expander("How this is measured"):
    st.markdown(
        "- **Error** is actual demand minus the forecast made the day before.\n"
        "- **Average miss** adds up the size of every hourly error and divides by total demand, so large operators count for more.\n"
        "- **Ranked operators** are those whose forecast and demand are not known to cover different things. National figures use only these.\n"
        "- **Known faults put right** moves California's late hours back and takes battery charging out of its demand, and leaves "
        f"Southwest Power Pool out from 7 May 2025. [Each fault and its evidence]({REPO}/blob/main/docs/decisions/005-reporting-faults.md).\n"
        "- **Explained by weather** compares the error with how far the temperature forecast was off. Below zero means the pattern "
        "from earlier years did not carry over. The share is of the error's variance.\n"
        "- **Later revised** counts hours first captured within 48 hours whose demand changed afterwards. Changes after 35 days are not seen."
    )
st.caption(
    f"Data to {day_name}. Source: US Energy Information Administration, Form EIA-930, and "
    f"[Open-Meteo](https://open-meteo.com/) (CC BY 4.0). [Code and method]({REPO}). Not affiliated with EIA."
)
