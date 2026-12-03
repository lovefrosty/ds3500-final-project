"""Part 4: Boston vs U.S. page. Owner: TBD"""
import streamlit as st

from api_client import api_get  # noqa: F401

st.title("Is inflation worse in Boston?")

# TODO (Part 4):
# 1. Inputs: start year / end year, and a "smooth" slider (1 = off).
# 2. data = api_get("/boston-vs-us", {"start_year": ..., "end_year": ..., "smooth": ...})
# 3. One line chart with two lines: boston_yoy_pct and us_yoy_pct.
# 4. The summary as st.metric: average for each, and "Boston was higher in X of Y releases".
# 5. A short note that Boston is published every other month, so only those months are compared.
st.info("Coming soon (Part 4).")
