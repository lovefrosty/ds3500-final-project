"""Home page. Run from the PersonalInflation/ folder:

    streamlit run app/Home.py

This page already works end to end (Streamlit -> API -> cache -> SQLite),
so it's a quick way to check your setup.
"""
import pandas as pd
import streamlit as st

from api_client import api_get

st.set_page_config(page_title="Personal Inflation", page_icon="🧾", layout="wide")

st.title("How much have prices gone up for you?")
st.write(
    "The official inflation rate is an average across the whole country. "
    "Your own rate depends on what you spend money on. Use the pages in the "
    "sidebar to see which prices rose the most, work out your personal rate, "
    "see what old money is worth today, and compare Boston with the U.S."
)

health = api_get("/health")
if health["price_rows"] == 0:
    st.warning("The database is empty. Run: python scripts/load_data.py")
    st.stop()

st.subheader("Official prices in the U.S. since 2000")
data = api_get("/series/all_items/prices", {"start_year": 2000})
chart = pd.DataFrame(data["points"])
chart["date"] = pd.to_datetime(chart["date"])
st.line_chart(chart, x="date", y="value", y_label="Price index (1982-84 = 100)")

first = chart.iloc[0]
last = chart.iloc[-1]
change = (last["value"] / first["value"] - 1) * 100
st.metric(
    label=f"Change from {first['date']:%b %Y} to {last['date']:%b %Y}",
    value=f"{change:.0f}%",
)
st.caption(f"{health['price_rows']:,} monthly prices loaded from FRED (U.S. Bureau of Labor Statistics).")
