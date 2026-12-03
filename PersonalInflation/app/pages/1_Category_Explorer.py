"""Part 1: Category explorer page. Owner: TBD"""
import streamlit as st

from api_client import api_get, series_options  # noqa: F401

st.title("Which prices rose the most?")

# TODO (Part 1):
# 1. Inputs: st.multiselect of categories (names from series_options("category")),
#    and a start year / end year (st.slider or two st.number_input).
# 2. data = api_get("/explorer", {"keys": [...], "start_year": ..., "end_year": ...})
# 3. A line chart of every category's index (start year = 100), so they share one scale.
# 4. The ranking as a table or bar chart: biggest increase first.
st.info("Coming soon (Part 1).")
