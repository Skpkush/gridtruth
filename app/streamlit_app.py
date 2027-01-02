"""GridTruth web page. Run from the project folder: streamlit run app/streamlit_app.py"""

import sys
from pathlib import Path

import streamlit as st

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE.parent))
from app import look  # noqa: E402

st.set_page_config(page_title="GridTruth: how wrong are US grid forecasts?", page_icon="⚡", layout="wide")
look.style()
pages = [st.Page(HERE / "us_page.py", title="US forecasts", default=True)]
# The comparison appears once the warehouse has published it.
if "countries" in look.load_or_stop():
    pages.append(st.Page(HERE / "india_page.py", title="India and the US", url_path="india"))
st.navigation(pages, position="top" if len(pages) > 1 else "hidden").run()
