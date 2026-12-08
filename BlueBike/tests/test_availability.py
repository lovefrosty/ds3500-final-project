"""Part 3 tests: the simulation, the availability function, and the endpoint."""
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

import pytest
from fastapi.testclient import TestClient

from bluebike.availability_calculation import (
    BadTargetTime,
    StationOffline,
    TargetNotToday,
    UnknownStation,
    parse_target_time,
    predict_availability,
    save_prediction,
)
from bluebike.db import get_connection
from bluebike.live import LiveFeedError
from bluebike.simulate import rate_segments, simulate, simulate_availability

BOSTON = ZoneInfo("America/New_York")


# ---------------------------------------------------------------- simulation

def test_no_slots_means_no_chance():
    assert simulate_availability(0, 0, [(30, 6.0, 6.0)]) == (0.0, 0.0)


def test_chances_are_probabilities():
    p_bike, p_dock = simulate_availability(5, 5, [(60, 4.0, 4.0)], n_sims=500, seed=1)
    assert 0.0 <= p_bike <= 1.0 and 0.0 <= p_dock <= 1.0


def test_lopsided_rates_drain_a_station():
    """More rides leaving than arriving -> longer horizon, lower chance of a bike."""
    short = simulate_availability(6, 4, [(30, 12.0, 1.0)], n_sims=1500, seed=2)[0]
    long = simulate_availability(6, 4, [(120, 12.0, 1.0)], n_sims=1500, seed=2)[0]
    assert short > long
    assert long < 0.5


def test_empty_station_can_still_get_a_bike():
    p_bike, _ = simulate_availability(0, 12, [(30, 6.0, 6.0)], n_sims=2000, seed=3)
    assert 0.0 < p_bike < 0.8


def test_full_station_has_no_free_dock():
    p_bike, p_dock = simulate_availability(0, 12, [(30, 6.0, 6.0)], n_sims=1500, seed=4)
    assert p_dock > p_bike  # no bikes now -> most runs still have a free dock


def test_matches_the_exact_markov_chain():
    """0 bikes, 15 docks, 8 rides each way per hour, 30 min -> P(bike) = 0.706."""
    p_bike, _ = simulate_availability(0, 15, [(30, 8.0, 8.0)], n_sims=20000, seed=11)
    assert abs(p_bike - 0.706) < 0.02


def test_seed_makes_it_reproducible():
    a = simulate_availability(3, 9, [(45, 5.0, 4.0)], n_sims=800, seed=7)
    b = simulate_availability(3, 9, [(45, 5.0, 4.0)], n_sims=800, seed=7)
    assert a == b


def test_rate_segments_split_on_the_hour():
    start = datetime(2026, 10, 28, 10, 20, tzinfo=BOSTON)
    target = datetime(2026, 10, 28, 12, 5, tzinfo=BOSTON)
    segs = rate_segments(start, target, lambda dt: (dt.hour, 2.0))
    assert [round(m) for m, _, _ in segs] == [40, 60, 5]
    assert segs[0][1] == 10 and segs[2][1] == 12


def test_part4_adapter_matches_the_simulation(monkeypatch):
    """Part 4 calls simulate(station, bikes, docks, start, target); it must be
    the same numbers as the app's path with the same rates."""
    monkeypatch.setattr("bluebike.model.predict_rates", lambda sid, dt: (6.0, 6.0))
    start = datetime(2026, 10, 28, 9, 0, tzinfo=BOSTON)
    target = datetime(2026, 10, 28, 9, 30, tzinfo=BOSTON)
    via_adapter = simulate("A32010", 8, 7, start, target, n_sims=1000, seed=3)
    direct = simulate_availability(8, 7, [(30, 6.0, 6.0)], n_sims=1000, seed=3)
    assert via_adapter == direct


def test_rate_segments_empty_when_target_is_not_later():
    now = datetime(2026, 10, 28, 10, 0, tzinfo=BOSTON)
    assert rate_segments(now, now, lambda dt: (1.0, 1.0)) == []


# -------------------------------------------------------------------- setup

def make_db(tmp_path):
    conn = get_connection(tmp_path / "test.db")
    conn.execute(
        "INSERT INTO stations (station_id, gbfs_id, name, lat, lon, capacity)"
        " VALUES ('A32010', 'uuid-1', 'Mass Ave', 42.35, -71.09, 15)"
    )
    conn.commit()
    return conn


def at(day, hour, minute=0):
    """Boston-local time on a fixed October day (EDT)."""
    return datetime(2026, 10, day, hour, minute, tzinfo=BOSTON)


LIVE = {"station_id": "A32010", "bikes": 8, "ebikes": 1, "docks": 7,
        "is_renting": True, "is_returning": True, "last_reported": None,
        "fetched_at": "2026-10-28T13:00:00Z"}


# ------------------------------------------------------------------ parsing

def test_naive_time_is_boston_local():
    utc, local = parse_target_time("2026-10-28T09:00")
    assert local.hour == 9
    assert utc == local


def test_utc_time_is_converted():
    utc, local = parse_target_time("2026-10-28T13:00:00Z")
    assert local.hour == 9
    assert utc.hour == 13


def test_bad_time_raises():
    with pytest.raises(BadTargetTime):
        parse_target_time("next tuesday")


# ------------------------------------------------------- same-day validation

def test_past_time_raises(tmp_path):
    conn = make_db(tmp_path)
    with pytest.raises(BadTargetTime):
        predict_availability(conn, "A32010", "2026-10-28T08:00", now=at(28, 9), live=LIVE)


def test_after_midnight_raises(tmp_path):
    conn = make_db(tmp_path)
    with pytest.raises(TargetNotToday, match="midnight"):
        predict_availability(conn, "A32010", "2026-10-29T00:10", now=at(28, 22), live=LIVE)


def test_exactly_midnight_raises(tmp_path):
    conn = make_db(tmp_path)
    with pytest.raises(TargetNotToday):
        predict_availability(conn, "A32010", "2026-10-29T00:00", now=at(28, 22), live=LIVE)


def test_late_tonight_is_allowed(tmp_path):
    conn = make_db(tmp_path)
    result = predict_availability(
        conn, "A32010", "2026-10-28T23:59", now=at(28, 22),
        live=LIVE, rates_at=lambda dt: (4.0, 4.0), n_sims=200,
    )
    assert result["minutes_until"] == 119
    assert result["method"] == "live+model"


def test_unknown_station_raises(tmp_path):
    conn = make_db(tmp_path)
    with pytest.raises(UnknownStation):
        predict_availability(conn, "NOPE", "2026-10-28T09:00", now=at(28, 8))


def test_station_missing_from_feed_raises(tmp_path, monkeypatch):
    conn = make_db(tmp_path)
    monkeypatch.setattr("bluebike.availability_calculation.get_live_status", lambda c, s: None)
    with pytest.raises(StationOffline):
        predict_availability(conn, "A32010", "2026-10-28T09:30", now=at(28, 9))


# --------------------------------------------------------------- live path

def test_live_path_uses_the_count(tmp_path):
    conn = make_db(tmp_path)
    result = predict_availability(
        conn, "A32010", "2026-10-28T09:30", now=at(28, 9),
        live=LIVE, rates_at=lambda dt: (6.0, 6.0), n_sims=1000,
    )
    assert result["method"] == "live+model"
    assert result["bikes_now"] == 8 and result["docks_now"] == 7
    assert result["p_bike"] > 0.8
    assert result["minutes_until"] == 30
    assert result["departures_per_hour"] == 6.0


def test_empty_station_and_full_station(tmp_path):
    conn = make_db(tmp_path)
    empty = predict_availability(
        conn, "A32010", "2026-10-28T09:30", now=at(28, 9),
        live={**LIVE, "bikes": 0, "docks": 15},
        rates_at=lambda dt: (8.0, 8.0), n_sims=1000,
    )
    # empty is transient: with 8 rides in and out per hour, ~70% of runs have
    # a bike half an hour later (matches the exact Markov chain, see above).
    assert 0.55 < empty["p_bike"] < 0.85
    assert empty["p_dock"] > 0.95

    full = predict_availability(
        conn, "A32010", "2026-10-28T09:30", now=at(28, 9),
        live={**LIVE, "bikes": 15, "docks": 0},
        rates_at=lambda dt: (8.0, 8.0), n_sims=1000,
    )
    assert full["p_bike"] > 0.99
    assert 0.55 < full["p_dock"] < 0.85


def test_station_with_no_slots_is_treated_as_offline(tmp_path):
    """0 bikes and 0 docks is a closed station, not a 0% forecast."""
    conn = make_db(tmp_path)
    with pytest.raises(StationOffline):
        predict_availability(
            conn, "A32010", "2026-10-28T09:30", now=at(28, 9),
            live={**LIVE, "bikes": 0, "docks": 0},
            rates_at=lambda dt: (4.0, 4.0), n_sims=100,
        )


def test_closed_station_has_zero_chance(tmp_path):
    conn = make_db(tmp_path)
    result = predict_availability(
        conn, "A32010", "2026-10-28T09:30", now=at(28, 9),
        live={**LIVE, "is_renting": False, "is_returning": False},
        rates_at=lambda dt: (4.0, 4.0), n_sims=200,
    )
    assert result["p_bike"] == 0.0 and result["p_dock"] == 0.0


def test_saves_a_prediction_row(tmp_path):
    conn = make_db(tmp_path)
    result = predict_availability(
        conn, "A32010", "2026-10-28T09:30", now=at(28, 9),
        live={**LIVE, "bikes": 4, "docks": 9},
        rates_at=lambda dt: (4.0, 4.0), n_sims=200,
    )
    row_id = save_prediction(conn, result)
    row = conn.execute("SELECT * FROM predictions WHERE id = ?", (row_id,)).fetchone()
    assert row["station_id"] == "A32010"
    assert row["method"] == "live+model"
    assert row["bikes_now"] == 4
    assert row["p_bike"] == result["p_bike"]


# --------------------------------------------------------------------- API

def api_client(tmp_path, monkeypatch, live=LIVE):
    db = tmp_path / "api.db"
    make_db(tmp_path).close()
    import shutil
    shutil.copy(tmp_path / "test.db", db)

    import api.deps
    monkeypatch.setattr(api.deps, "get_connection", lambda: get_connection(db))
    monkeypatch.setattr("bluebike.availability_calculation._now", lambda: at(28, 9).astimezone(timezone.utc))
    monkeypatch.setattr("bluebike.model.predict_rates", lambda station_id, dt: (6.0, 6.0))
    if isinstance(live, Exception):
        def boom(conn, station_id):
            raise live
        monkeypatch.setattr("bluebike.availability_calculation.get_live_status", boom)
    else:
        monkeypatch.setattr("bluebike.availability_calculation.get_live_status", lambda c, s: live)

    from api.main import app
    return TestClient(app)


def test_endpoint_shapes_and_errors(tmp_path, monkeypatch):
    client = api_client(tmp_path, monkeypatch)

    ok = client.get("/availability", params={"station_id": "A32010",
                                             "target_time": "2026-10-28T09:30"})
    assert ok.status_code == 200
    body = ok.json()
    for key in ("station_id", "target_time", "bikes_now", "docks_now", "p_bike", "p_dock", "method"):
        assert key in body
    assert 0.0 <= body["p_bike"] <= 1.0
    assert body["method"] == "live+model"

    assert client.get("/availability", params={"station_id": "NOPE",
                                               "target_time": "2026-10-28T09:30"}).status_code == 404
    assert client.get("/availability", params={"station_id": "A32010",
                                               "target_time": "nonsense"}).status_code == 422
    assert client.get("/availability", params={"station_id": "A32010",
                                               "target_time": "2026-10-28T08:00"}).status_code == 422
    late = client.get("/availability", params={"station_id": "A32010",
                                               "target_time": "2026-10-29T00:10"})
    assert late.status_code == 422
    assert "midnight" in late.json()["detail"]


def test_endpoint_404_when_station_not_in_feed(tmp_path, monkeypatch):
    client = api_client(tmp_path, monkeypatch, live=None)
    r = client.get("/availability", params={"station_id": "A32010",
                                            "target_time": "2026-10-28T09:30"})
    assert r.status_code == 404
    assert "out of service" in r.json()["detail"]


def test_endpoint_503_when_feed_is_down(tmp_path, monkeypatch):
    client = api_client(tmp_path, monkeypatch, live=LiveFeedError("feed down"))
    r = client.get("/availability", params={"station_id": "A32010",
                                            "target_time": "2026-10-28T09:30"})
    assert r.status_code == 503
