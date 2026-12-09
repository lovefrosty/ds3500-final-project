# Team Contracts

These are the agreements that let all four of us build at the same time.
**If you need to change one, tell the group first.**

## 1. Station IDs
Everywhere in the database and API, `station_id` is the **trip-file station code**
(e.g. `A32010`), not the long GBFS id. `stations.gbfs_id` maps between them;
only live-feed code needs it.

## 2. Database (SQLite, `data/bluebikes.db`; full schema in `db/schema.sql`)

| Table | Filled by | Used by | Columns |
|---|---|---|---|
| `stations` | Part 0 (`load_stations.py`) | everyone | station_id, gbfs_id, name, lat, lon, capacity |
| `hourly_flows` | Part 0 (`build_flows.py`) | Part 2 | station_id, date, hour, day_of_week, month, departures, arrivals |
| `rate_model` | Part 2 (`train_model.py`) | Part 2's `predict_rates()` | station_id, day_of_week, hour, departures, arrivals |
| `status_snapshots` | Part 0 (`import_bu_logs.py`, fixed: Oct 7 – Dec 3) | Part 4 | station_id, ts, bikes, ebikes, docks, is_renting, is_returning, last_reported |
| `predictions` | Part 3 | — | id, created_at, station_id, target_time, bikes_now, docks_now, p_bike, p_dock, method |
| `backtest_results` | Part 4 (`run_backtest.py`) | Part 4 | station_id, start_time, target_time, horizon_min, bikes_now, docks_now, p_bike, p_dock, base_p_bike, base_p_dock, had_bike, had_dock, method |

- Times in `hourly_flows` (date, hour) are **Boston local time**.
- Times in `status_snapshots.ts` and `predictions` are **UTC ISO** (`2026-12-01T23:05:00Z`).
- `hourly_flows` includes zero rows: an hour with no trips is stored as 0, not left out.
- Always open the database with `bluebike.db.get_connection()` (API routes: `Depends(get_db)`).

## 3. Model interface (Part 2 builds it, Part 3 uses it): `bluebike/model.py`
```python
predict_rates(station_id: str, target_dt: datetime) -> tuple[float, float]
# (departures_per_hour, arrivals_per_hour), target_dt in Boston local time
```
The trained model is the `rate_model` table: average departures and arrivals per
hour for each station, day of week and hour (`python scripts/train_model.py`).
Until it has rows, `predict_rates` returns placeholder `(4.0, 2.0)`. Read it only
through `predict_rates()`; restart the API after retraining.

## 4. Live data: `bluebike/gbfs.py`
`fetch_station_status(gbfs_to_code)` returns current bikes/docks for every station.
Don't call it per request: use the cached lookup in `bluebike/live.py` (Part 1),
which Part 1's `/stations/{id}/status` endpoint and Part 3 both share:
```python
get_live_status(conn, station_id) -> dict | None
# {station_id, bikes, ebikes, docks, is_renting, is_returning, last_reported, fetched_at}
# None if the live feed doesn't list the station; raises LiveFeedError if the feed is down.
```

## 5. API endpoints (one router file each)

| Endpoint | Owner | File |
|---|---|---|
| `GET /stations`, `GET /stations/{id}` | Part 0 (done) | `api/routers/stations.py` |
| `GET /stations/{id}/status` | Part 1 | `api/routers/stations.py` |
| `GET /forecast` | Part 2 | `api/routers/forecast.py` |
| `GET /availability` | Part 3 | `api/routers/availability.py` |
| `GET /accuracy`, `GET /accuracy/summary` | Part 4 | `api/routers/history.py` |

Expected response shapes are in the docstring at the top of each router file.

## 6. Files each person owns
| Part | API | Page | Test |
|---|---|---|---|
| 1 Station Explorer | `api/routers/stations.py`, `bluebike/live.py` | `app/pages/1_Station_Explorer.py` | `tests/test_explorer.py` |
| 2 Demand model | `api/routers/forecast.py`, `bluebike/model.py`, `scripts/train_model.py` | none: shown on `app/pages/3_Availability.py` | `tests/test_forecast.py` |
| 3 Availability | `api/routers/availability.py`, `bluebike/availability_calculation.py`, `bluebike/simulate.py` | `app/pages/3_Availability.py` | `tests/test_availability.py` |
| 4 Accuracy check | `api/routers/history.py`, `bluebike/accuracy.py`, `scripts/run_backtest.py` | `app/pages/4_Accuracy_Check.py` | `tests/test_accuracy.py` |
| Shared look | none | `app/Home.py` (phone frame, tabs, home screen), `app/style.css`, `.streamlit/config.toml` | none |

## 7. Git workflow
1. `git checkout main && git pull`
2. `git checkout -b feature/<your-part>` (e.g. `feature/availability`)
3. Commit and push often; open a PR into `main` when your piece works.
4. **Someone else reviews and merges.** Merge as soon as each piece works, not all on the last day.
