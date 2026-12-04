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
| `status_snapshots` | Part 0 (`import_bu_logs.py`, fixed: Oct 7 – Dec 3) | Parts 1, 3, 4 | station_id, ts, bikes, ebikes, docks, is_renting, is_returning, last_reported |
| `predictions` | Part 3 | Part 4 | id, created_at, station_id, target_time, bikes_now, docks_now, p_bike, p_dock, method |

- Times in `hourly_flows` (date, hour) are **Boston local time**.
- Times in `status_snapshots.ts` and `predictions` are **UTC ISO** (`2026-12-01T23:05:00Z`).
- `hourly_flows` includes zero rows: an hour with no trips is stored as 0, not left out.
- Always open the database with `bluebike.db.get_connection()` (API routes: `Depends(get_db)`).

## 3. Model interface (Part 2 builds it, Part 3 uses it): `bluebike/model.py`
```python
predict_rates(station_id: str, target_dt: datetime) -> tuple[float, float]
# (departures_per_hour, arrivals_per_hour), target_dt in Boston local time
```
Trained model saved to `models/rate_model.pkl`. Until it exists, `predict_rates`
returns placeholder `(4.0, 2.0)` so Part 3 isn't blocked.

## 4. Live data: `bluebike/gbfs.py`
`fetch_station_status(gbfs_to_code)` returns current bikes/docks per station.
Part 1's `/stations/{id}/status` endpoint should cache it (~60 s) so Part 3 can reuse it.

## 5. API endpoints (one router file each)

| Endpoint | Owner | File |
|---|---|---|
| `GET /stations`, `GET /stations/{id}` | Part 0 (done) | `api/routers/stations.py` |
| `GET /stations/{id}/status`, `GET /stations/{id}/empty-rates` | Part 1 | `api/routers/stations.py` |
| `GET /forecast` | Part 2 | `api/routers/forecast.py` |
| `GET /availability` | Part 3 | `api/routers/availability.py` |
| `GET /history`, `GET /history/accuracy` | Part 4 | `api/routers/history.py` |

Expected response shapes are in the docstring at the top of each router file.

**`GET /stations/{id}/empty-rates`** (Part 1, also Part 3's long-range fallback) returns
168 rows, one per day of week × hour, in Boston time:
```json
[{"day_of_week": 2, "hour": 7, "days": 7, "empty_rate": 0.12, "full_rate": 0.0,
  "fallback": false}, ...]
```
`day_of_week`: 0 = Monday … 6 = Sunday. `days` = how many past days the rate is based on.
If fewer than 4 days, the rate comes from all weekdays (or all weekends) at that hour and
`fallback` is `true`. Method details: README, "How we measure how often a station runs empty or full".

## 6. Files each person owns
| Part | API | Page | Test |
|---|---|---|---|
| 1 Station Explorer | `api/routers/stations.py` (TODOs) | `app/pages/1_Station_Explorer.py` | `tests/test_explorer.py` |
| 2 Demand model | `api/routers/forecast.py`, `bluebike/model.py`, `scripts/train_model.py` | `app/pages/2_Forecast.py` | `tests/test_forecast.py` |
| 3 Availability | `api/routers/availability.py`, `bluebike/simulate.py` | `app/pages/3_Availability.py` | `tests/test_availability.py` |
| 4 History | `api/routers/history.py` | `app/pages/4_History.py` | `tests/test_history.py` |

## 7. Git workflow
1. `git checkout main && git pull`
2. `git checkout -b feature/<your-part>` (e.g. `feature/availability`)
3. Commit and push often; open a PR into `main` when your piece works.
4. **Someone else reviews and merges.** Merge as soon as each piece works, not all on the last day.
