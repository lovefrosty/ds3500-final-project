"""Small helper every Streamlit page uses to call the FastAPI server."""
import os

import requests
import streamlit as st

API_URL = os.environ.get("BLUEBIKE_API_URL", "http://127.0.0.1:8000")


def api_get(path: str, **params):
    """GET {API_URL}{path}. Shows a friendly error and returns None on failure."""
    try:
        resp = requests.get(f"{API_URL}{path}", params=params or None, timeout=30)
    except requests.ConnectionError:
        st.error(f"Can't reach the API at {API_URL}. Is `uvicorn api.main:app` running?")
        return None
    if resp.status_code != 200:
        try:
            detail = resp.json().get("detail", resp.text)
        except ValueError:
            detail = resp.text
        st.error(f"API error {resp.status_code}: {detail}")
        return None
    return resp.json()


@st.cache_data(ttl=3600)
def _station_options_cached() -> dict[str, str]:
    stations = api_get("/stations")
    if not stations:
        # Raise instead of returning {}: Streamlit never caches exceptions, so a page
        # opened before the API was running recovers as soon as the API starts.
        raise RuntimeError("no stations")
    return {f"{s['name']} ({s['station_id']})": s["station_id"] for s in stations}


def station_options() -> dict[str, str]:
    """{'Station name (ID)': station_id} for dropdowns; {} if the API is down."""
    try:
        return _station_options_cached()
    except RuntimeError:
        return {}
