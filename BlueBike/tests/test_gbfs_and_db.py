"""Part 0 tests: GBFS parsing, the station loader, and the stations API."""
import sys
from datetime import datetime, timezone
from pathlib import Path

from fastapi.testclient import TestClient

from bluebike.db import get_connection
from bluebike.gbfs import parse_station_info, parse_station_status

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from load_stations import save_stations  # noqa: E402

INFO = {"data": {"stations": [
    {"station_id": "uuid-1", "short_name": "A32010", "name": "Mass Ave", "lat": 42.35,
     "lon": -71.09, "capacity": 15},
    {"station_id": "uuid-2", "short_name": "B32006", "name": "Fenway", "lat": 42.34,
     "lon": -71.10, "capacity": 19},
]}}
STATUS = {"data": {"stations": [
    {"station_id": "uuid-1", "num_bikes_available": 3, "num_ebikes_available": 1,
     "num_docks_available": 12, "is_renting": 1, "is_returning": 1, "last_reported": 1764633600},
    {"station_id": "uuid-2", "num_bikes_available": 0, "num_docks_available": 19,
     "is_renting": 1, "is_returning": 1, "last_reported": 1764633600},
    {"station_id": "uuid-new", "num_bikes_available": 5, "num_docks_available": 5},
]}}


def test_parse_station_info_uses_trip_codes():
    rows = parse_station_info(INFO)
    assert rows[0]["station_id"] == "A32010"
    assert rows[0]["gbfs_id"] == "uuid-1"


def test_parse_station_status_maps_codes_and_skips_unknown():
    """Live lookups (Parts 1 and 3) get counts keyed by our station codes."""
    gbfs_to_code = {"uuid-1": "A32010", "uuid-2": "B32006"}
    when = datetime(2025, 12, 1, 23, 0, tzinfo=timezone.utc)
    rows = parse_station_status(STATUS, gbfs_to_code, fetched_at=when)
    assert len(rows) == 2  # "uuid-new" isn't in our stations table: skipped
    first = rows[0]
    assert (first["station_id"], first["bikes"], first["docks"]) == ("A32010", 3, 12)
    assert first["ts"] == "2025-12-01T23:00:00Z"


def test_load_stations_updates_in_place(tmp_path):
    conn = get_connection(tmp_path / "test.db")
    save_stations(conn, parse_station_info(INFO))
    changed = parse_station_info(INFO)
    changed[0]["capacity"] = 20
    save_stations(conn, changed)  # rerun: updates, doesn't duplicate
    rows = conn.execute("SELECT station_id, capacity FROM stations ORDER BY station_id").fetchall()
    assert [tuple(r) for r in rows] == [("A32010", 20), ("B32006", 19)]


def test_stations_api(tmp_path, monkeypatch):
    db = tmp_path / "api.db"
    save_stations(get_connection(db), parse_station_info(INFO))
    import api.deps
    monkeypatch.setattr(api.deps, "get_connection", lambda: get_connection(db))
    from api.main import app

    client = TestClient(app)
    assert client.get("/health").status_code == 200
    names = [s["name"] for s in client.get("/stations").json()]
    assert names == ["Fenway", "Mass Ave"]
    assert client.get("/stations/A32010").json()["capacity"] == 15
    assert client.get("/stations/NOPE").status_code == 404
