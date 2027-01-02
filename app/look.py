"""Colours, styles and small helpers that every page shares."""

import logging
import os
from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st

from app import metrics, source

REPO = "https://github.com/Skpkush/gridtruth"

# Amber is what happened, teal is the forecast or the comparison, and slate is a size with no direction.
AMBER, TEAL, SLATE, INK, MUTED, GRID = "#d9730d", "#00829b", "#45707c", "#12282e", "#566b71", "#dfe8ea"
DEEP, DEEP_AMBER, DEEP_TEAL, DEEP_TEXT, DEEP_GRID = "#0f3b46", "#d8841a", "#2fa3b3", "#c4d8dc", "#285460"


def style():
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
.st-key-evidence, .st-key-change, .st-key-lookup, .st-key-compare {{ margin-top: 3rem; }}
@media (max-width: 640px) {{ .st-key-figures [data-testid="stColumn"] {{ min-width: calc(50% - 1rem); flex: 1 1 calc(50% - 1rem); }}
  .st-key-figures [data-testid="stMetricValue"] {{ font-size: 2rem; }} }}
.swatch {{ display: inline-block; width: 1.1em; height: 0.7em; margin-right: 0.4em; border-radius: 2px; }}
.keys {{ display: flex; flex-wrap: wrap; gap: 0.35rem 1.5rem; font-size: 1rem; }}
</style>""")


@st.cache_data(ttl=3600, show_spinner="Loading the latest figures")
def load(folder):
    return metrics.load(folder) if folder else source.fetch()


def load_or_stop():
    """The exported figures. If they cannot be had, show a message and stop the page."""
    # A local export wins. Online there is none, so the page downloads the published files.
    local = Path(os.environ.get("GRIDTRUTH_DATA", Path(__file__).parent / "data"))
    try:
        return load(str(local) if local.exists() else None)
    except Exception:
        logging.exception("could not load data")
        st.error("The figures could not be loaded. Please try again in a few minutes.")
        st.stop()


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


def years():
    return alt.Axis(format="%Y", tickCount="year", grid=False)
