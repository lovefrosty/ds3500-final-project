# 🚲 Bluebikes Availability

**Will there be a bike when I get there? Will there be a dock?**
Pick a Bluebikes station and a time, and the app estimates your chance of
finding a bike to ride and an empty dock to park in.

It combines a model trained on Bluebikes trip history (how many bikes leave
and arrive each hour) with the live station feed (how many are there now),
then simulates the time until you arrive.

Streamlit → HTTP → FastAPI → SQLite + trained model.

## Team and features
| Part | Feature | Owner | Branch | Test |
|---|---|---|---|---|
| 0 | Data foundation: station loader, live GBFS collector, trip-history pipeline | Kai | `main` | `tests/test_trips.py`, `tests/test_gbfs_and_db.py` |
| 1 | Station Explorer: live status + how often a station runs empty/full | Kai | `feature/station-explorer` | `tests/test_explorer.py` |
| 2 | Demand model: hourly departures/arrivals forecast | _TBD_ | `feature/forecast` | `tests/test_forecast.py` |
| 3 | Availability: % chance of a bike / a dock | _TBD_ | `feature/availability` | `tests/test_availability.py` |
| 4 | Prediction history + accuracy check | _TBD_ | `feature/history` | `tests/test_history.py` |

See **[CONTRACTS.md](CONTRACTS.md)** for the shared tables, function signatures and endpoints.

## Setup
Requires Python 3.10+.
```bash
python -m venv .venv && source .venv/bin/activate   # optional but recommended
pip install -r requirements.txt
```

## Getting the data
**Quick start (teammates):** `data/sample.db` is in the repo (20 busiest stations,
one month). Point everything at it:
```bash
export BLUEBIKE_DB=data/sample.db
```

**Full data:**
```bash
python scripts/load_stations.py          # station list from the live feed
python scripts/build_flows.py            # downloads ~14 months of trips -> hourly_flows
caffeinate -i python scripts/collect_gbfs.py   # live snapshots every 5 min; leave running
```
- Trip files come from https://s3.amazonaws.com/hubway-data/ (`YYYYMM-bluebikes-tripdata.zip`)
  and are cached in `data/raw/`. Pick months: `python scripts/build_flows.py 202510 202511`.
- The collector only records while it runs; snapshots start from when we launched it.
- `python scripts/make_sample_db.py` rebuilds `data/sample.db` from the full database.

## Run the app
Two terminals, both from the repo root:
```bash
uvicorn api.main:app --reload        # API at http://127.0.0.1:8000 (docs at /docs)
streamlit run app/Home.py            # app at http://localhost:8501
```

## Tests
```bash
pytest
```

## Data sources
- Bluebikes trip history and station data: https://bluebikes.com/system-data
- Live station status (GBFS): https://gbfs.bluebikes.com/gbfs/gbfs.json

## Limitations
- The model doesn't see rebalancing trucks that move bikes between stations.
- Predictions are most reliable within ~2–3 hours; further out we fall back to historical patterns.
- Live-snapshot history only goes back to when our collector started.
