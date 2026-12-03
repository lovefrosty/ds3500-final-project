"""Part 3: Purchasing power page. Owner: TBD"""
import streamlit as st

from api_client import api_get, series_options  # noqa: F401

st.title("What is old money worth today?")

# TODO (Part 3):
# 1. Inputs: amount (st.number_input), from year, to year, and which prices to use
#    (series_options() for every series, default "All items (U.S.)").
# 2. data = api_get("/purchasing-power", {"amount": ..., "from_year": ..., "to_year": ..., "key": ...})
# 3. Headline sentence: "$100 in 2010 buys what $X buys in 2025" (st.metric works well).
# 4. A line chart of "points" so users see how it grew year by year.
st.info("Coming soon (Part 3).")
