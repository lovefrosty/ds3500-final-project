"""Part 1 tests: live station status (GET /stations/{id}/status) and its cache."""
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from bluebike import gbfs, live
from bluebike.db import get_connection
from bluebike.gbfs import parse_station_info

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
     "num_docks_available": 12, "is_renting": 1, "is_returning": 1,
     "last_reported": 1764633600},
    # uuid-2 (Fenway) missing from the feed: out of service
]}}


@pytest.fixture
def feed(monkeypatch):
    """Fake GBFS feed. feed["calls"] counts downloads; set feed["fail"] to simulate an outage."""
    state = {"calls": 0, "fail": False}

    def fake_fetch_json(url, timeout=20):
        state["calls"] += 1
        if state["fail"]:
            raise OSError("network down")
        return STATUS

    monkeypatch.setattr(gbfs, "fetch_json", fake_fetch_json)
    live.clear_cache()
    yield state
    live.clear_cache()


@pytest.fixture
def clock(monkeypatch):
    t = {"now": 1000.0}
    monkeypatch.setattr(live, "_now", lambda: t["now"])
    return t


@pytest.fixture
def client(tmp_path, monkeypatch):
    db = tmp_path / "api.db"
    save_stations(get_connection(db), parse_station_info(INFO))
    import api.deps
    monkeypatch.setattr(api.deps, "get_connection", lambda: get_connection(db))
    from api.main import app
    return TestClient(app)


def test_status_returns_live_counts(client, feed):
    resp = client.get("/stations/A32010/status")
    assert resp.status_code == 200
    body = resp.json()
    assert body["name"] == "Mass Ave"
    assert body["capacity"] == 15
    assert (body["bikes"], body["ebikes"], body["docks"]) == (3, 1, 12)
    assert body["is_renting"] is True and body["is_returning"] is True
    assert body["last_reported"] == "2025-12-02T00:00:00Z"
    assert body["fetched_at"].endswith("Z")


def test_unknown_station_is_404(client, feed):
    assert client.get("/stations/NOPE/status").status_code == 404


def test_station_missing_from_feed_is_404_with_reason(client, feed):
    resp = client.get("/stations/B32006/status")
    assert resp.status_code == 404
    assert "out of service" in resp.json()["detail"]


def test_feed_down_is_503(client, feed):
    feed["fail"] = True
    assert client.get("/stations/A32010/status").status_code == 503


def test_feed_is_cached_about_a_minute(client, feed, clock):
    client.get("/stations/A32010/status")
    client.get("/stations/B32006/status")  # different station, same download
    clock["now"] += 59
    client.get("/stations/A32010/status")
    assert feed["calls"] == 1

    clock["now"] += 2  # 61 s after the first download: stale
    client.get("/stations/A32010/status")
    assert feed["calls"] == 2
