"""Part 1: Station Explorer page."""
import streamlit as st

from api_client import api_get, station_options  # noqa: F401

st.title("Station Explorer")

# TODO (Part 1): Pick a station -> live bikes/docks (GET /stations/{id}/status) and a chart of how often it is empty or full by hour (GET /stations/{id}/empty-rates).
st.info("Coming soon (Part 1).")
