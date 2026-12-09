"""Streamlit entry point. Run from the repo root:

    streamlit run app/Home.py

Each file in app/pages/ becomes its own page in the sidebar.
"""
import streamlit as st

from api_client import API_URL, api_get

st.set_page_config(page_title="Bluebikes Availability", page_icon="🚲", layout="wide")
st.title("🚲 Will there be a bike?")
st.write(
    "Pick a Bluebikes station and a time, and we'll estimate your chances of "
    "finding a bike to ride or an empty dock to park in."
)

health = api_get("/health")
if health:
    stations = api_get("/stations") or []
    st.success(f"Connected to the API at {API_URL}: {len(stations)} stations loaded.")

st.markdown(
    """
**Pages**
1. **Station Explorer**: live bikes and docks at any station, right now
2. **Availability**: your chance of finding a bike or a dock, from the live count plus expected rides in and out
3. **Accuracy Check**: how often our % chances were right, tested on 8 weeks of past station counts
"""
)
