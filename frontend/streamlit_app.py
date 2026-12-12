"""
streamlit_app.py
----------------
ConsumerGuard AI web interface. It talks to the FastAPI backend over HTTP.

Run with (backend first):
    uvicorn backend.main:app --host 127.0.0.1 --port 8000
    streamlit run frontend/streamlit_app.py

Or start both with:
    python run.py
"""

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import streamlit as st

from frontend.ui import session, sidebar, theme
from frontend.ui.views import about, account, admin, assistant, guidance, home, signin, sources

_PAGES = (
    # key, module, browser tab title
    ("home", home, "Home"),
    ("assistant", assistant, "AI Complaint Assistant"),
    ("sources", sources, "Consumer Rights & Legal Sources"),
    ("guidance", guidance, "Complaint Guidance"),
    ("about", about, "About"),
    ("signin", signin, "Sign in"),
    ("account", account, "Account & settings"),
    ("admin", admin, "Admin dashboard"),
)

st.set_page_config(
    page_title="ConsumerGuard AI",
    page_icon=str(PROJECT_ROOT / "frontend" / "ui" / "logo.svg"),
    layout="wide",
    initial_sidebar_state="auto",  # open on desktop, closed drawer on phones
)


def _make_pages() -> dict:
    pages: dict = {}
    for key, module, title in _PAGES:
        pages[key] = st.Page(
            lambda module=module: module.render(pages),
            title=title,
            url_path=key,
            default=key == "home",
        )
    return pages


pages = _make_pages()
# Every page is registered so deep links work; protected pages check access themselves.
current = st.navigation(list(pages.values()), position="hidden")

theme.apply()
session.init()
session.sync_browser()
sidebar.render(pages, next((k for k, _, title in _PAGES if title == current.title), "home"))
current.run()
