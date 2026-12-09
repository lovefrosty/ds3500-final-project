"""Part 3: Availability page — pick a station and a time later today."""
from datetime import datetime, time, timedelta
from typing import Any, cast
from zoneinfo import ZoneInfo

import streamlit as st

from api_client import api_get, station_options

BOSTON = ZoneInfo("America/New_York")
LAST_SLOT = time(23, 55)


def as_chance(p: float) -> str:
    """Show a chance as a whole percent, but never as 100% or 0%: nothing is
    certain, so anything that would round up to 100% is shown as 99.9%, and
    anything that would round down to 0% is shown as <1%."""
    text = f"{p:.0%}"
    if text == "100%":
        return "99.9%"
    if text == "0%":
        return "<1%"
    return text

st.title("Availability")
st.write("Pick a station and when you plan to get there. We'll estimate your chance of "
         "finding a bike to ride and an empty dock to park in.")
st.caption("Predictions are same-day only: from now until midnight tonight (Boston time).")

stations = station_options()
if not stations:
    st.stop()

now = datetime.now(BOSTON)
target_soonest = min(now + timedelta(minutes=30), datetime.combine(now.date(), LAST_SLOT, tzinfo=BOSTON))
if target_soonest <= now:
    st.info("It's almost midnight — Bluebikes predictions restart just after midnight.")
    st.stop()

with st.form("availability"):
    left, right = st.columns([3, 1])
    label = left.selectbox("Station", sorted(stations), key="availability_station")
    clock = right.time_input("Time today (Boston)", value=target_soonest.time(), step=300,
                             key="availability_time")
    submitted = st.form_submit_button("Check availability", type="primary")

if submitted:
    station_id = stations[label]
    target = datetime.combine(now.date(), clock).replace(tzinfo=BOSTON)

    if target <= now:
        st.warning("That time has already passed — pick a later time today.")
        st.stop()

    payload = api_get("/availability", station_id=station_id, target_time=target.isoformat())
    if payload is None:
        st.stop()
    data = cast(dict[str, Any], payload)

    st.subheader(data["name"])
    when_local = datetime.fromisoformat(data["target_time"].replace("Z", "+00:00")).astimezone(BOSTON)
    st.caption(f"You want to be there {when_local:%-I:%M %p} — {data['minutes_until']} minutes from now.")

    bike_col, dock_col = st.columns(2)
    with bike_col:
        st.metric("Chance of a bike", as_chance(data["p_bike"]))
        st.progress(min(max(data["p_bike"], 0.0), 1.0))
        st.caption(f"{data['bikes_now']} bikes there now")
    with dock_col:
        st.metric("Chance of an empty dock", as_chance(data["p_dock"]))
        st.progress(min(max(data["p_dock"], 0.0), 1.0))
        st.caption(f"{data['docks_now']} free docks there now")

    st.caption(
        f"Modelled: {data['bikes_now']} bikes and {data['docks_now']} docks right now, "
        f"then {data['n_sims']:,} simulated runs of the next {data['minutes_until']} min "
        f"using about {data['departures_per_hour']:.1f} rides leaving and "
        f"{data['arrivals_per_hour']:.1f} arriving per hour."
    )
    st.caption("Does not know about rebalancing trucks, so it only predicts within today.")

    with st.expander("What these numbers mean"):
        st.write(
            "- **Chance of a bike** is the share of simulated futures where at least one bike "
            "is at the station when you arrive — not a guarantee.\n"
            "- **Chance of an empty dock** is the share where at least one dock is free.\n"
            "- The numbers come from the current count plus how many rides usually leave and "
            "arrive at this station at this time of day."
        )
