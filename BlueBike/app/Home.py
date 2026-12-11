"""Streamlit entry point and app shell. Run from the BlueBike folder:

    streamlit run app/Home.py

This file draws what every screen shares (the phone-style frame, the top bar
and the bottom tab bar), then runs the screen you picked. The screens are the
home() function below and the files in app/pages/.

The look: colors and fonts are in .streamlit/config.toml, the layout is in
app/style.css. Pages don't need any styling code of their own.
"""
from pathlib import Path

import streamlit as st

from api_client import api_get, station_options

APP_DIR = Path(__file__).parent

st.set_page_config(
    page_title="Bluebikes Availability",
    page_icon="🚲",
    layout="centered",
    initial_sidebar_state="collapsed",
)
st.html(f"<style>{(APP_DIR / 'style.css').read_text()}</style>")


def home():
    """The home screen: what the app does, and a way into each screen."""
    st.html(
        """
        <div class="hero">
          <div class="hero-eyebrow">Boston · later today</div>
          <div class="hero-title">Will there be a bike when I get there?</div>
          <div class="hero-text">Pick a station and a time before midnight. We'll estimate your
          chance of finding a bike to ride and an empty dock to park in.</div>
        </div>
        """
    )
    with st.container(key="cta"):
        st.page_link(availability, label="Check a station", icon=":material/arrow_forward:")

    st.html(
        """
        <div class="section-label">How it works</div>
        <div class="formula">
          <div class="formula-step"><span class="formula-icon">📍</span>
            <div><b>Live count</b><br><span>bikes and docks there right now</span></div></div>
          <div class="formula-op">±</div>
          <div class="formula-step"><span class="formula-icon">🔁</span>
            <div><b>Expected rides</b><br><span>leaving and arriving each hour, from trip history</span></div></div>
          <div class="formula-op">=</div>
          <div class="formula-step"><span class="formula-icon">🎯</span>
            <div><b>Your chance</b><br><span>simulated 2,000 times up to your arrival</span></div></div>
        </div>
        """
    )

    st.html('<div class="section-label">Explore</div>')
    for page, blurb in [
        (explorer, "Live bikes, e-bikes and empty docks at any station."),
        (availability, "Your % chance of a bike or a dock, later today."),
        (accuracy, "How often our % chances were right, over 8 weeks."),
    ]:
        with st.container(key=f"tile_{page.url_path}"):
            st.page_link(page, label=page.title, icon=page.icon)
            st.caption(blurb)

    health = api_get("/health")
    if health:
        st.html(
            f'<div class="status"><span class="status-dot"></span>Live · '
            f"{len(station_options()):,} stations</div>"
        )
        if health.get("database", "").endswith("sample.db"):
            st.caption("Running on the sample data in the repo (20 busiest stations). "
                       "See the README to build the full data.")


home_page = st.Page(home, title="Home", icon=":material/home:", default=True)
explorer = st.Page("pages/1_Station_Explorer.py", title="Explore",
                   icon=":material/location_on:", url_path="explore")
availability = st.Page("pages/3_Availability.py", title="Availability",
                       icon=":material/pedal_bike:", url_path="availability")
accuracy = st.Page("pages/4_Accuracy_Check.py", title="Accuracy",
                   icon=":material/insights:", url_path="accuracy")
tabs = [home_page, explorer, availability, accuracy]

current = st.navigation(tabs, position="hidden")  # our own tab bar below replaces the sidebar

with st.container(key="appbar"):
    st.html(
        '<div class="appbar"><span class="appbar-logo">pedal_bike</span>'
        '<span class="appbar-name">Bluebikes</span>'
        '<span class="appbar-tag">Availability</span></div>'
    )

# Drawn before the page runs, so it still shows if a page stops early (e.g. API down).
# style.css pins it to the bottom of the screen.
with st.container(key="tabbar", horizontal=True):
    for number, tab in enumerate(tabs):
        with st.container(key=f"tab_{number}"):
            st.page_link(tab, label=tab.title, icon=tab.icon)
# Color the current tab (Streamlit doesn't mark it in a way CSS can find)
st.html(f"<style>.st-key-tab_{tabs.index(current)} a {{ color: var(--bb-blue) !important; }}</style>")

current.run()
