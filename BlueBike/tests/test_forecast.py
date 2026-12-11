"""Part 2 tests: hourly demand forecast (GET /forecast)."""
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from bluebike.db import get_connection
from bluebike.gbfs import parse_station_info

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from load_stations import save_stations  # noqa: E402

# Two fake stations, same format as test_explorer.py
INFO = {"data": {"stations": [
    {"station_id": "uuid-1", "short_name": "A32010", "name": "Mass Ave", "lat": 42.35,
     "lon": -71.09, "capacity": 15},
    {"station_id": "uuid-2", "short_name": "B32006", "name": "Fenway", "lat": 42.34,
     "lon": -71.10, "capacity": 19},
]}}

VALID_STATION = "A32010"
TEST_DATE = "2026-12-05"


@pytest.fixture
def client(tmp_path, monkeypatch):
    """API client backed by a temporary database containing the two fake stations."""
    db = tmp_path / "api.db"
    save_stations(get_connection(db), parse_station_info(INFO))
    import api.deps
    monkeypatch.setattr(api.deps, "get_connection", lambda: get_connection(db))
    from api.main import app
    return TestClient(app)


def test_forecast_returns_24_hours_in_order(client):
    resp = client.get("/forecast", params={"station_id": VALID_STATION, "date": TEST_DATE})
    assert resp.status_code == 200
    body = resp.json()
    assert len(body["hours"]) == 24
    assert [h["hour"] for h in body["hours"]] == list(range(24))




def test_forecast_values_are_non_negative_numbers(client):
    resp = client.get("/forecast", params={"station_id": VALID_STATION, "date": TEST_DATE})
    assert resp.status_code == 200
    for h in resp.json()["hours"]:
        assert isinstance(h["departures"], (int, float))
        assert isinstance(h["arrivals"], (int, float))
        assert h["departures"] >= 0
        assert h["arrivals"] >= 0


def test_forecast_echoes_station_and_date(client):
    resp = client.get("/forecast", params={"station_id": VALID_STATION, "date": TEST_DATE})
    assert resp.status_code == 200
    body = resp.json()
    assert body["station_id"] == VALID_STATION
    assert body["date"] == TEST_DATE


def test_unknown_station_is_404(client):
    resp = client.get("/forecast", params={"station_id": "NOPE", "date": TEST_DATE})
    assert resp.status_code == 404


def test_malformed_date_is_422(client):
    resp = client.get("/forecast", params={"station_id": VALID_STATION, "date": "12-05-2026"})
    assert resp.status_code == 422


# --- The model itself: averages per station, day of week and hour ---------------

@pytest.fixture
def tiny_db(tmp_path):
    """A database with two Tuesdays (day_of_week=1) at 8am of trips.

    Station A had 2 then 4 departures, station B had 0 then 2; arrivals are 1
    everywhere. Plus one row AFTER the training cutoff that must be ignored.
    """
    conn = get_connection(tmp_path / "tiny.db")
    conn.executemany(
        "INSERT INTO hourly_flows (station_id, date, hour, day_of_week, month, departures, arrivals) "
        "VALUES (?, ?, 8, 1, ?, ?, 1)",
        [("A", "2026-09-01", 9, 2), ("A", "2026-09-08", 9, 4),
         ("B", "2026-09-01", 9, 0), ("B", "2026-09-08", 9, 2),
         ("A", "2026-10-13", 10, 99)],  # after the cutoff: not used
    )
    conn.commit()
    return conn


def test_model_is_the_station_average(tiny_db):
    from bluebike.model import lookup_rates, read_model
    from train_model import save_model
    assert save_model(tiny_db) == 2  # one row each for A and B (Tuesday, 8am)
    model = read_model(tiny_db)
    assert lookup_rates(model, "A", 1, 8) == (3.0, 1.0)  # (2 + 4) / 2; the 99 is ignored
    assert lookup_rates(model, "B", 1, 8) == (1.0, 1.0)  # (0 + 2) / 2


def test_unknown_station_gets_the_all_stations_average(tiny_db):
    from bluebike.model import lookup_rates, read_model
    from train_model import save_model
    save_model(tiny_db)
    model = read_model(tiny_db)
    assert lookup_rates(model, "NEW", 1, 8) == (2.0, 1.0)  # (3 + 1) / 2


def test_no_model_yet_reads_as_none(tmp_path):
    from bluebike.model import read_model
    assert read_model(get_connection(tmp_path / "empty.db")) is None