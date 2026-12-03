"""Shared test setup: a small fake database every test can use.

The fake prices are the same for every month of a year, so the expected
answers are easy to work out by hand. Expected numbers for each feature
are listed in CONTRACTS.md section 8.

    key               2019   2020   2021   months
    all_items          100    102    105   every month
    boston_all_items   100    103    106   odd months only (like the real data)
    rent               100    104    110   every month
    groceries          100    101    104   every month
    gasoline           100     90    120   every month

How to use it in your test file:

    def test_something(client):
        response = client.get("/series")
        assert response.status_code == 200
"""
import pandas as pd
import pytest
from fastapi.testclient import TestClient

from inflation.db import get_connection
from inflation.storage import PriceStorage

ALL_MONTHS = list(range(1, 13))
ODD_MONTHS = [1, 3, 5, 7, 9, 11]

FAKE_SERIES = [
    # key, fred_id, name, kind, region, {year: value}, months
    ("all_items", "CPIAUCNS", "All items (U.S.)", "all_items", "US",
     {2019: 100, 2020: 102, 2021: 105}, ALL_MONTHS),
    ("boston_all_items", "CUURA103SA0", "All items (Boston)", "all_items", "Boston",
     {2019: 100, 2020: 103, 2021: 106}, ODD_MONTHS),
    ("rent", "CUUR0000SEHA", "Rent", "category", "US",
     {2019: 100, 2020: 104, 2021: 110}, ALL_MONTHS),
    ("groceries", "CUUR0000SAF11", "Groceries", "category", "US",
     {2019: 100, 2020: 101, 2021: 104}, ALL_MONTHS),
    ("gasoline", "CUUR0000SETB01", "Gasoline", "category", "US",
     {2019: 100, 2020: 90, 2021: 120}, ALL_MONTHS),
]


def make_prices(yearly_values, months):
    """Build a DataFrame with one row per month and the year's value in each."""
    rows = []
    for year, value in yearly_values.items():
        for month in months:
            rows.append({"date": pd.Timestamp(year=year, month=month, day=1), "value": value})
    return pd.DataFrame(rows)


@pytest.fixture
def db(tmp_path, monkeypatch):
    """A temporary database filled with the fake series. Yields an open connection."""
    monkeypatch.setenv("INFLATION_DB", str(tmp_path / "test.db"))
    conn = get_connection()
    storage = PriceStorage(conn)
    for key, fred_id, name, kind, region, yearly_values, months in FAKE_SERIES:
        storage.save_series(key, fred_id, name, kind, region)
        storage.save_prices(key, make_prices(yearly_values, months))
    yield conn
    conn.close()


@pytest.fixture
def client(db):
    """A TestClient for the API, using the fake database and an empty cache."""
    from api.deps import cache
    from api.main import app

    cache.clear()
    with TestClient(app) as test_client:
        yield test_client
    cache.clear()
