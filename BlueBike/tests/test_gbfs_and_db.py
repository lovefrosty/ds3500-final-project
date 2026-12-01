"""Part 0 tests: GBFS parsing, collector storage, and the stations API."""
import sys
from datetime import datetime, timezone
from pathlib import Path

from fastapi.testclient import TestClient

from bluebike.db import get_connection, table_counts
from bluebike.gbfs import parse_station_info, parse_station_status

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from collect_gbfs import gbfs_map, save_snapshot  # noqa: E402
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


def test_collector_saves_snapshot(tmp_path):
    conn = get_connection(tmp_path / "test.db")
    save_stations(conn, parse_station_info(INFO))
    when = datetime(2025, 12, 1, 23, 0, tzinfo=timezone.utc)
    rows = parse_station_status(STATUS, gbfs_map(conn), fetched_at=when)
    assert len(rows) == 2  # unknown station skipped
    save_snapshot(conn, rows)
    save_snapshot(conn, rows)  # same timestamp again: ignored, not duplicated
    assert table_counts(conn)["status_snapshots"] == 2
    row = conn.execute("SELECT * FROM status_snapshots WHERE station_id='A32010'").fetchone()
    assert (row["bikes"], row["docks"], row["ts"]) == (3, 12, "2025-12-01T23:00:00Z")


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
