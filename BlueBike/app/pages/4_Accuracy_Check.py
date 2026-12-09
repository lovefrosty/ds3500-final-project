"""Part 4: Accuracy check page. Are our % chances right?

Pick a station (or all), how far ahead, and bike or dock, and see how our
predictions did against what really happened in the backtest.
"""
import pandas as pd
import requests
import streamlit as st

from api_client import API_URL, api_get, station_options

HORIZONS = {"30 minutes": 30, "1 hour": 60, "3 hours": 180, "6 hours": 360, "12 hours": 720}
HORIZON_NAMES = {minutes: name for name, minutes in HORIZONS.items()}

st.title("Accuracy check")
st.caption(
    "We tested our predictions on 8 weeks of past station counts: pretend it's a past "
    "moment, predict like the app would, then check what really happened."
)

options = station_options()
if not options:
    st.stop()  # api_get has already shown why


# The backtest results only change when someone reruns run_backtest.py, but on
# the full database each call reads ~600,000 rows (1-6 s). So we keep each
# answer for 10 minutes: changing a dropdown back, or switching pages and
# coming back, is then instant. After rerunning the backtest, wait 10 minutes
# or restart Streamlit to see the new results.
@st.cache_data(ttl=600, show_spinner="Loading accuracy results...")
def _fetch(path: str, **params) -> dict:
    """GET from the API, kept for 10 minutes.

    Raises on any failure instead of returning None: Streamlit never caches
    exceptions, so a failed call is tried again next time.
    """
    resp = requests.get(f"{API_URL}{path}", params=params or None, timeout=60)
    resp.raise_for_status()
    return resp.json()


def cached_get(path: str, **params):
    """Like api_get, but cached. On failure, api_get shows the usual friendly error."""
    try:
        return _fetch(path, **params)
    except requests.RequestException:
        return api_get(path, **params)


def backtest_has_run():
    """False if nobody has run the backtest on this database yet (the API answers 404).

    This fetches the bike summary, which the page shows further down anyway,
    so the check costs nothing extra: the second request comes from the cache.
    """
    try:
        _fetch("/accuracy/summary", kind="bike")
    except requests.HTTPError as error:
        return error.response.status_code != 404
    except requests.RequestException:
        return True  # let api_get below show the usual "can't reach the API" message
    return True


if not backtest_has_run():
    st.info(
        "No accuracy results on this database yet. In a terminal in the BlueBike folder, run "
        "`python scripts/run_backtest.py` (about 1 minute on the sample data), then refresh this "
        "page. If you started the API with `BLUEBIKE_DB` set, set it the same way first."
    )
    st.stop()

# What the users pick
station_col, horizon_col, kind_col = st.columns([3, 2, 2])
station_label = station_col.selectbox("Station", ["All stations"] + list(options))
horizon_label = horizon_col.selectbox("How far ahead", ["All"] + list(HORIZONS))
kind_label = kind_col.radio("Checking for", ["A bike", "An empty dock"])

kind = "bike" if kind_label == "A bike" else "dock"
thing = "a bike" if kind == "bike" else "an empty dock"

params = {"kind": kind}
if station_label != "All stations":
    params["station_id"] = options[station_label]
if horizon_label != "All":
    params["horizon_min"] = HORIZONS[horizon_label]

report = cached_get("/accuracy", **params)
if report is None:
    st.stop()

if report["method"] != "simulate":
    st.warning(
        "These predictions come from a temporary stand-in, not the real simulation yet. "
        "Rerun `python scripts/run_backtest.py` once Part 3 is merged."
    )

# Headline numbers 
tests_col, rate_col, model_col, base_col = st.columns(4)
tests_col.metric("Tests", f"{report['tests']:,}")
rate_col.metric(f"Really had {thing}", f"{report['actual_rate']:.0%}")
model_col.metric("Our score", f"{report['model_score']:.3f}")
base_col.metric("Baseline score", f"{report['baseline_score']:.3f}")
st.caption(
    "Score = how far off our % chances were, on average. Lower is better. "
    "The baseline is the simple guess \"what you see now is what you'll get\"."
)

if report["model_beats_baseline"]:
    st.success("Our predictions beat the simple baseline here.")
else:
    st.info("Our predictions did not beat the simple baseline here.")

# Calibration 
st.subheader("When we said X%, how often was it true?")
st.caption("If our % chances can be trusted, the two bars in each group are about the same height.")

said_col = "We said (avg %)"
real_col = f"Really had {thing} (%)"
calibration = pd.DataFrame(report["calibration"])
calibration[said_col] = (calibration["predicted"] * 100).round(1)
calibration[real_col] = (calibration["actual"] * 100).round(1)
st.bar_chart(calibration.set_index("bucket")[[said_col, real_col]], stack=False, y_label="%")

table = calibration.rename(columns={"bucket": "We said", "tests": "Tests"})
st.dataframe(table[["We said", "Tests", said_col, real_col]], hide_index=True)

# The big picture: by horizon, and busy vs. quiet stations 
st.subheader("The big picture (all stations)")
summary = cached_get("/accuracy/summary", kind=kind)
if summary is None:
    st.stop()

by_horizon = pd.DataFrame(summary["by_horizon"])
by_horizon["How far ahead"] = by_horizon["horizon_min"].map(HORIZON_NAMES)
by_horizon = by_horizon.rename(
    columns={"tests": "Tests", "model_score": "Our score", "baseline_score": "Baseline score"}
)
st.markdown("**Further ahead is harder.** Lower scores are better.")
by_horizon["Hours ahead"] = by_horizon["horizon_min"] / 60
st.line_chart(
    by_horizon.set_index("Hours ahead")[["Our score", "Baseline score"]],
    x_label="Hours ahead", y_label="Score",
)
st.dataframe(by_horizon[["How far ahead", "Tests", "Our score", "Baseline score"]], hide_index=True)

busy_vs_quiet = pd.DataFrame(summary["busy_vs_quiet"]).rename(
    columns={"group": "Stations", "stations": "How many", "tests": "Tests",
             "model_score": "Our score", "baseline_score": "Baseline score"}
)
st.markdown(
    "**Busy vs. quiet stations.** Busy stations (the busier half by trips per hour) get more "
    "rebalancing trucks, which our model can't see, so we expect them to be less accurate."
)
st.dataframe(busy_vs_quiet, hide_index=True)
