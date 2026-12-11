# Bluebikes Availability

**Will there be a bike when I get there? Will there be a dock?**

Pick a Boston-area Bluebikes station and an arrival time later today. The app
shows the live inventory and estimates the chance of finding a bike to rent
and an empty dock for a return.

Streamlit calls FastAPI over HTTP. FastAPI reads the live Bluebikes GBFS feed
and a local SQLite database. The demand model is a table of hourly rates built
with SQL from historical trips.

## Quick start

Requires Python 3.10+. Start from the repository root.

```bash
cd BlueBike
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m uvicorn api.main:app --host 127.0.0.1 --port 8000
```

Open a second terminal in the same `BlueBike` folder for Streamlit.

```bash
source .venv/bin/activate
python -m streamlit run app/Home.py --server.address 127.0.0.1
```

Open [the app](http://localhost:8501) or [the API docs](http://127.0.0.1:8000/docs).
On a fresh clone, the app automatically opens the bundled sample. It has
20 stations, hourly rates, historical snapshots and precomputed Accuracy
results. Explore and Availability need an internet connection to the
Bluebikes live feed.

The API selects `BLUEBIKE_DB` if set, otherwise `data/bluebikes.db` if it
contains stations, otherwise `data/sample.db`. The
[health endpoint](http://127.0.0.1:8000/health) reports the selected database.
To use the sample alongside a full database, launch the API with
`BLUEBIKE_DB=data/sample.db` from the `BlueBike` folder.

## Demo walkthrough

Use a full database with saved backtest results to show the numbers in this README.

1. Open **Explore** and select **Forsyth St at Huntington Ave (B32062)**. Show
   the live bikes, e-bikes and empty docks.
2. Open **Availability**, select the same station and enter a time about 30
   minutes ahead. Select **Check availability**. Point to the hourly departure
   and arrival rates below the two probability cards.
3. Open **Accuracy → All stations → All → A bike**. Show the model and baseline
   Brier scores. Scroll for calibration and the horizon chart. Choose **An
   empty dock** to see the corresponding dock results.

Load Accuracy before presenting so the results are cached. Choose the target
time shortly before the demo because the prediction must be in the future.
The live counts and probabilities will change.

## Team and system features

| Part | Owner | Feature and API | Tests | Pull requests |
|---|---|---|---|---|
| 0 | Kai Hamazaki | Station metadata, trip history and historical count ingestion, `GET /stations` | [Trip processing](tests/test_trips.py), [GBFS and database](tests/test_gbfs_and_db.py) | [Explorer and data foundation](https://github.com/lovefrosty/ds3500-final-project/pull/3) |
| 1 | Kai Hamazaki | Station Explorer and shared live feed cache, `GET /stations/{id}/status` | [Live inventory and cache](tests/test_explorer.py) | [Station Explorer](https://github.com/lovefrosty/ds3500-final-project/pull/3) |
| 2 | Arnav Bose | Hourly departure and arrival model, `GET /forecast` | [Hourly forecast and endpoint](tests/test_forecast.py) | [Forecast API and tests](https://github.com/lovefrosty/ds3500-final-project/pull/5), [trained model](https://github.com/lovefrosty/ds3500-final-project/pull/6) |
| 3 | Padraig Judge | Simulation and bike and dock probabilities, `GET /availability` | [Simulation and same-day validation](tests/test_availability.py) | [Availability](https://github.com/lovefrosty/ds3500-final-project/pull/7) |
| 4 | Khanh Hoang | Historical replay, scores and calibration, `GET /accuracy` and `GET /accuracy/summary` | [Replay, scoring and endpoints](tests/test_accuracy.py) | [Backtest and accuracy API](https://github.com/lovefrosty/ds3500-final-project/pull/4), [accuracy tests and polish](https://github.com/lovefrosty/ds3500-final-project/pull/10) |

The team integrated all four features into one Streamlit app. Follow-up work
[stored the hourly model in SQLite](https://github.com/lovefrosty/ds3500-final-project/pull/9),
[combined Forecast and Availability](https://github.com/lovefrosty/ds3500-final-project/pull/11),
and [polished the mobile layout](https://github.com/lovefrosty/ds3500-final-project/pull/13).

### Live station state

One GBFS status request covers the network. FastAPI caches it for 60 seconds.
Explore and Availability share the live lookup. Explore shows bikes, e-bikes,
empty docks and station status. Availability uses the same data as its starting
state.

### Demand model

One SQL query averages hourly departures and arrivals by station, weekday and
hour and stores the two rates in `rate_model`. If a station/time combination is
missing, it uses the all-station average for that weekday and hour.

To check the rate model, we fit on May–August 2026 and scored 90,288 station-hours
in the held-out window (Oct 1–6 in the project dataset). Against a baseline of
each station's overall hourly average, departure mean absolute error fell from
1.264 to 0.886 bikes per station-hour. Arrival error fell from 1.276 to 0.877.
The final rate table uses trips through Oct 6, before the historical
availability evaluation begins.

### Availability simulation

For each minute in the wait, draw separate Poisson counts for departures and
arrivals using the applicable hourly rates divided by 60. Add the simulated
arrivals, subtract the simulated departures, and clip the count between zero
and the usable capacity (starting bikes plus empty docks). Rates change at
hour boundaries. After 2,000 simulations, report the fractions of runs that
end with at least one bike and at least one empty dock, respectively.

Predictions are limited to later the same day in Boston time. The cards round
the percentages and display values that round to 0% and 100% as `<1%` and
`99.9%`. Successful live forecasts are saved to `predictions`.

### Historical backtest

Use a historical station snapshot as the starting count and compare the
prediction with the nearest snapshot within ten minutes of the target time.
Start times are sampled every three hours from 6 a.m. to 9 p.m. in Boston.
The backtest
covers 30 minutes, 1 hour, 3 hours, 6 hours and 12 hours ahead and skips cases
that cross midnight, lack a nearby snapshot, or start at a station with no
usable slots.

The backtest uses the same simulation logic with 500 runs per case for speed.
It writes to `backtest_results`. The **persistence baseline** predicts that
the station will have a bike or dock later if it has one at the start.

## Full-data results

Station-count snapshots from Oct 7 to Dec 3, 2026 yielded **608,028
station/start/horizon cases across 594 stations**. Each case scores both
outcomes. The **Brier score** averages the squared difference between the
forecast probability and what happened (1 if available, 0 otherwise).
Lower is better.

| Outcome | Model Brier score | Persistence | Observed availability |
|---|---:|---:|---:|
| At least one bike | **0.037** | 0.065 | 93.7% |
| At least one empty dock | **0.030** | 0.051 | 95.3% |

| Bike forecast horizon | 30 min | 1 h | 3 h | 6 h | 12 h |
|---|---:|---:|---:|---:|---:|
| Model Brier score | **0.0241** | **0.0307** | **0.0441** | **0.0509** | **0.0514** |
| Persistence | 0.0325 | 0.0451 | 0.0775 | 0.1012 | 0.1124 |

- The model beat persistence at each tested horizon for bikes and docks.
  The 12-hour result is based on same-day cases that had enough history.
- In the 70–80% bike probability bucket, the average prediction was 75% and
  a bike was available 77% of the time. In the under-10% bucket, the average
  prediction was 4% and observed availability was 12%.
- Bike Brier scores were 0.052 in the busier group and 0.022 in the quieter
  group. The app groups stations by average hourly trip activity.

The Accuracy screen filters the headline scores and calibration by station and
horizon. The horizon and busy/quiet charts summarize all stations for the
selected outcome.

## Limitations

- Rebalancing trucks can change counts without any corresponding rider trips.
  The model does not have truck data and only predicts through the current day.
- Poisson draws use separate arrival and departure rates. Bunched trips after a
  train or event can depart from those assumptions. The model also lacks weather
  and seasonal features.
- The backtest covers about eight weeks. Snapshot coverage was thinner after
  Nov 22, and the low-probability bike estimates were too pessimistic in this
  sample.

## Reproduce the full-data demo

The full database is generated locally as `data/bluebikes.db` (about 700 MB with
the backtest). Build it from `BlueBike` using the environment from Quick start.

```bash
export BLUEBIKE_DB="$PWD/data/bluebikes.db"
python scripts/load_stations.py
python scripts/build_flows.py 202605 202606 202607 202608 202610
python scripts/import_bu_logs.py --start 2026-10-07 --end 2026-12-03
python scripts/train_model.py
python scripts/run_backtest.py
```

The full database can also be copied from a teammate who has it. Start both
servers as in Quick start and check the API's selected database. The month
list reproduces the original dataset. The full backtest
can take tens of minutes, and scores can vary slightly on reruns. After
rebuilding the model or backtest, restart the API and Streamlit to clear their
caches.

To regenerate the bundled sample from the full database, run
`python scripts/make_sample_db.py`, then
`BLUEBIKE_DB=data/sample.db python scripts/run_backtest.py`.

## Data sources

- [Bluebikes system data](https://bluebikes.com/system-data),
  [trip archive](https://s3.amazonaws.com/hubway-data/) and
  [live GBFS station feed](https://gbfs.bluebikes.com/gbfs/gbfs.json).
  The trip downloads are cached in `data/raw/`.
- The BU BA780 [Running on Empty team](https://github.com/qigrace-ui/bluebikes-running-on-empty)
  [station logger](https://github.com/AdhamKhouly/bluebikes-logger) recorded
  the roughly 10-minute station snapshots. The fixed CSVs are committed in
  `data/raw/bu-logs/`.
- [Bluebikes Data License Agreement](https://bluebikes.com/data-license-agreement).

## Code and tests

| Path | Purpose |
|---|---|
| `api/routers/` | FastAPI endpoints |
| `app/` | Streamlit interface and HTTP client |
| `bluebike/` | Feed, model, simulation and backtest logic |
| `scripts/` | Database build, model training and historical replay |
| `db/schema.sql` | SQLite schema |
| `tests/` | Unit and API tests |
| [CONTRACTS.md](CONTRACTS.md) | Shared schema, function signatures and API contracts |

Run `python -m pytest -q` from `BlueBike`.
