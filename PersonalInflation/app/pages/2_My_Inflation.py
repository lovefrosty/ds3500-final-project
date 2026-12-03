"""Part 2: My inflation page. Owner: TBD"""
import streamlit as st

from api_client import api_get, api_post, series_options  # noqa: F401

st.title("What's your personal inflation rate?")

# TODO (Part 2):
# 1. One st.number_input per category: "How much do you spend on rent per month?"
#    (category names and keys from series_options("category")), plus start/end year.
# 2. result = api_post("/personal-inflation", {"spending": {...}, "start_year": ..., "end_year": ...})
# 3. Headline: two st.metric side by side, your rate vs the official rate.
# 4. A bar chart of "breakdown" showing which category pushed your rate up the most.
# 5. Save and load profiles: a name box + "Save profile" button (api_post("/profiles", ...)),
#    and a dropdown of saved profiles (api_get("/profiles")) that fills in the inputs.
st.info("Coming soon (Part 2).")
