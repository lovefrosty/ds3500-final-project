"""How the Streamlit pages talk to the API. Every page imports from here.

    data = api_get("/series/rent/prices", {"start_year": 2000})
    data = api_post("/personal-inflation", {"spending": {...}, "start_year": 2020})

If something goes wrong, these show a clear message on the page and stop
the page, so each page doesn't need its own error handling.
"""
import os

import requests
import streamlit as st

API_URL = os.environ.get("INFLATION_API_URL", "http://127.0.0.1:8000")


def _error_message(response):
    """Turn the API's error into one readable sentence."""
    try:
        detail = response.json().get("detail", response.text)
    except ValueError:
        return response.text
    # FastAPI's 422 errors are a list of problems; show each one's message
    if isinstance(detail, list):
        return "; ".join(str(problem.get("msg", problem)) for problem in detail)
    return str(detail)


def _handle(response):
    if response.status_code >= 400:
        st.error(f"Error {response.status_code}: {_error_message(response)}")
        st.stop()
    return response.json()


def _cannot_connect():
    st.error(
        f"Can't reach the API at {API_URL}. Start it in another terminal with: "
        "uvicorn api.main:app --reload"
    )
    st.stop()


def api_get(path, params=None):
    """GET request. A list in params becomes ?keys=a&keys=b automatically."""
    try:
        response = requests.get(API_URL + path, params=params, timeout=10)
    except requests.exceptions.RequestException:
        _cannot_connect()
    return _handle(response)


def api_post(path, payload):
    """POST request with a JSON body."""
    try:
        response = requests.post(API_URL + path, json=payload, timeout=10)
    except requests.exceptions.RequestException:
        _cannot_connect()
    return _handle(response)


def series_options(kind=None):
    """{name: key} for dropdowns. kind="category" leaves out the all-items series."""
    options = {}
    for row in api_get("/series"):
        if kind is None or row["kind"] == kind:
            options[row["name"]] = row["key"]
    return options
