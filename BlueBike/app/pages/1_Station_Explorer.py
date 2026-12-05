"""Part 1: Station Explorer page. Pick a station, see its live bikes and docks."""
from datetime import datetime
from zoneinfo import ZoneInfo

import streamlit as st

from api_client import api_get, station_options

DEFAULT_STATION = "B32062"  # Forsyth St at Huntington Ave, next to Marino
BOSTON = ZoneInfo("America/New_York")

st.title("Station Explorer")
st.caption("Live bikes and docks from the Bluebikes feed.")

options = station_options()
if not options:
    st.stop()  # api_get has already shown why

labels = list(options)
ids = list(options.values())
label = st.selectbox(
    "Station", labels, index=ids.index(DEFAULT_STATION) if DEFAULT_STATION in ids else 0
)
station_id = options[label]

status = api_get(f"/stations/{station_id}/status")  # the API caches the feed ~60 s
if status is None:
    st.stop()  # api_get has already shown the API's message

refresh_col, time_col = st.columns([1, 5])
refresh_col.button("Refresh")  # any click reruns the page, which re-fetches
fetched = datetime.fromisoformat(status["fetched_at"].replace("Z", "+00:00")).astimezone(BOSTON)
as_of = fetched.strftime("%I:%M %p").lstrip("0")  # "7:42 PM" (no %-I: it fails on Windows)
time_col.caption(f"Live counts as of {as_of} · the feed is re-checked at most once a minute")

problems = []
if not status["is_renting"]:
    problems.append("isn't renting out bikes")
if not status["is_returning"]:
    problems.append("isn't accepting returns")
if problems:
    st.warning(f"This station {' and '.join(problems)} right now, so these numbers may not "
               "be usable.")

bikes_col, docks_col, cap_col = st.columns(3)
bikes_col.metric("Bikes available", status["bikes"])
if status["ebikes"] is not None:
    classic = status["bikes"] - status["ebikes"]
    bikes_col.caption(f"{classic} classic · {status['ebikes']} e-bikes")
docks_col.metric("Empty docks", status["docks"])
cap_col.metric("Capacity", status["capacity"] if status["capacity"] is not None else "n/a")
