# 🚲 Bluebikes Availability

**Will there be a bike when I get there? Will there be a dock?**
Pick a Bluebikes station and a time, and the app estimates your chance of
finding a bike to ride and an empty dock to park in.

It combines a model trained on Bluebikes trip history (how many bikes leave
and arrive each hour) with the live station feed (how many are there now),
then simulates the time until you arrive.

**Predictions are same-day only: from now until midnight tonight (Boston time).**
See "Why we only predict the same day" below.

Streamlit → HTTP → FastAPI → SQLite + trained model.

## Team and features
| Part | Feature | Owner | Branch | Test |
|---|---|---|---|---|
| 0 | Data foundation: station list, station-count history (BU log import), trip-history pipeline | Kai | `main` | `tests/test_trips.py`, `tests/test_gbfs_and_db.py` |
| 1 | Station Explorer: live bikes/docks for any station (the live count Part 3 starts from) | Kai | `feature/station-explorer` | `tests/test_explorer.py` |
| 2 | Demand model: how many bikes leave and arrive, by station and hour | Arnav | `feature/forecast-model`, `feature/simple-model` | `tests/test_forecast.py` |
| 3 | Availability: % chance of finding a bike / a dock, later today | Patty | `feature/availability` | `tests/test_availability.py` |
| 4 | Accuracy check: are our % chances right? | Khanh | `feature/accuracy` | `tests/test_accuracy.py` |
| All | Final polish: consistent look, home page, demo prep | Everyone | short branches off `main` | n/a |

## What each feature does
Each feature has its own API endpoint, test, branch and PR, and its own Streamlit page
except Part 2: its forecast is shown on the Availability page (Part 3), since
live count ± expected rides = the prediction.

### Part 1: Station Explorer (Kai)
**User:** picks a station → sees bikes, e-bikes and empty docks right now.
- Live counts: one download of the GBFS feed covers every station; it's cached ~60 s.
- The lookup is a plain function, `bluebike.live.get_live_status(conn, station_id)`,
  so Part 3 gets its starting count from the same cache (call it directly, not over HTTP).
- Endpoint: `GET /stations/{id}/status`

### Part 2: Demand model (Arnav)
**User:** sees the expected rides leaving and arriving per hour on the Availability
page (Part 3), next to the % chances they produce. No separate page.
- **The model:** for each station, day of week and hour, the average number of bikes
  that left and arrived in that hour (e.g. MIT, Tuesdays, 8am: 10.1 leaving, 15.9
  arriving). A station with no history gets the average of all stations.
  Built with one SQL query from `hourly_flows` into the `rate_model` table
  (`python scripts/train_model.py`, ~10 s).
- **Train on trips before Oct 7, 2026** so Part 4 can test on Oct 7 – Dec 3
  without the model having seen those weeks.
- **Must beat a simple baseline:** each station's overall average, the same number
  for every hour of every day. `train_model.py` tests both on Sep 1 – Oct 6, 2026
  (held back from the averages) and prints them side by side. Current result:
  departures: average miss 0.87 vs 1.19 bikes per station-hour, Poisson loss 0.056 vs 0.422
  (arrivals are similar).
- **Adding features later** (e.g. a month adjustment): each must beat the current
  model on the same test, the same way.
- Provides `predict_rates(station_id, target_dt)` for Part 3.
- Endpoint: `GET /forecast`

### Part 3: Availability (Patty)
**User:** picks a station and a time **later today** → sees % chance of finding a bike and % chance of finding a dock.
- Starts from the live count (Part 1's lookup), applies Part 2's rates for the
  minutes until the target time, simulates many times, reports the share of
  runs with ≥ 1 bike and ≥ 1 empty dock.
- **Same day only:** the target time must be after now and before midnight tonight
  (Boston time). Anything else returns a clear error (HTTP 422), e.g.
  "We can only predict up to midnight tonight." No historical fallback.
- Saves every prediction to the `predictions` table.
- Puts the simulation in `bluebike/simulate.py` as a plain function so Part 4 can reuse it.
- Endpoint: `GET /availability`

### Part 4: Accuracy check (Khanh)
**User:** picks a station (or all) and a time horizon (30 min, 1, 3, 6 or 12 hours) →
sees how accurate our % chances have been.
- **Backtest on our 8 weeks of snapshots:** pick past moments, use the snapshot at
  that moment as the "live" count, run Part 3's simulation with Part 2's rates,
  then check the snapshot at the target time: was there really a bike? A dock?
- Same rule as the app: the target time is always on the same day as the start
  moment (before midnight).
- Report results by horizon and by **busy vs. quiet stations**. Busy hubs get more
  rebalancing trucks, which the model can't see, so we expect them to be less accurate.
- Shows a calibration table/chart: "When we said 70–80%, there was a bike 74% of the time."
- Compares against a simple baseline ("there's a bike now, so there'll be one later")
  to show whether the model adds anything.
- Saves backtest results to its own `backtest_results` table, with what really happened and the baseline guess.
- Endpoints: `GET /accuracy`, `GET /accuracy/summary` - Page: `app/pages/4_Accuracy_Check.py`. "Busy" means the busier half of stations by average trips per hour.
- **Run it first:** `python scripts/run_backtest.py` fills the `backtest_results` table (about 1 minute on
  `sample.db`). Use the same `BLUEBIKE_DB` as the API, and rerun it whenever the model or data changes.
- **Tests** (`tests/test_accuracy.py`, 22 tests): finding the snapshot closest to a time (and gaps in the data), the midnight rule in Boston time (including daylight saving), the baseline guess, the backtest itself
(skips data gaps, past-midnight targets and out-of-service stations, and measures from the snapshot actually used), saving results without duplicates, the score and calibration math, the summary by horizon and busy vs. quiet, and both endpoints (normal requests, 404 and 422 errors, and the "backtest not run yet" case).

### Why we only predict the same day
The formula assumes **riders are the only thing changing a station's count**.
Bluebikes also moves bikes with **rebalancing trucks**, which aren't in the trip data.

- **Overnight, trucks dominate.** Center Plaza is empty 84% of weekdays at 4am and
  only 5% at 6am. Almost no one rides then; trucks restock it. Predicting across
  midnight would miss that every time.
- **During the day, a truck visit at any one station is rare.** In our snapshots
  (Oct 7 – Nov 22), jumps of 8+ bikes within 10–15 minutes, the sign of a truck,
  happened about 63 times a day across ~590 stations: roughly once every 9–10 days
  per station on average, more often at busy hubs.

So between "now" and a time later today, the chance a truck changes the count is
low, and the formula (live count ± riders arriving and leaving) holds up.
Part 4 checks this by horizon and by busy vs. quiet stations.

### Final polish (everyone, last 1–2 days)
Consistent colors and layout across pages, a clear home page, and a demo run-through.
Stretch goal if there's time: a map of nearby stations colored by chance of finding a bike.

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
```
- Trip files come from https://s3.amazonaws.com/hubway-data/ (`YYYYMM-bluebikes-tripdata.zip`)
  and are cached in `data/raw/`. Pick months: `python scripts/build_flows.py 202510 202511`.

**Station-count history (snapshots):**
```bash
python scripts/import_bu_logs.py --start 2026-10-07 --end 2026-12-03
```
Imports ~10-minute snapshots of every station logged by a BU BA780 team
([AdhamKhouly/bluebikes-logger](https://github.com/AdhamKhouly/bluebikes-logger),
from the [Running on Empty](https://github.com/qigrace-ui/bluebikes-running-on-empty) project).
**Oct 7 – Dec 3 is our fixed snapshot dataset; we are not collecting more.**
Coverage is near-complete from Oct 7 to about Nov 22 and thinner after that.
About 10 MB of database per day imported.

- `python scripts/make_sample_db.py` rebuilds `data/sample.db` from the full database.

## Run the app
Once per database (and again after the model or data changes), compute the accuracy results for page 4:
```bash
python scripts/run_backtest.py       # about 1 minute on sample.db
```
Then two terminals, both from the repo root:
```bash
uvicorn api.main:app --reload        # API at http://127.0.0.1:8000 (docs at /docs)
streamlit run app/Home.py            # app at http://localhost:8501
```
The app is laid out like a phone app: on a laptop it shows in a phone frame in the
middle of the window; on a phone it fills the screen. `app/Home.py` draws the shared
top bar and bottom tabs, colors and fonts are in `.streamlit/config.toml`, and the
layout is in `app/style.css`. Pages need no styling code of their own. Start Streamlit
from the BlueBike folder, or it won't find `.streamlit/config.toml`.

## Tests
```bash
pytest
```

## Data sources
- Bluebikes trip history and station data: https://bluebikes.com/system-data
- Live station status (GBFS): https://gbfs.bluebikes.com/gbfs/gbfs.json
- Historical station status, Sept–Dec 2026: logged by Adham Elkhouly and the BU BA780
  "Running on Empty" team, https://github.com/AdhamKhouly/bluebikes-logger.
  Bluebikes data is used under the Bluebikes Data License Agreement
  (https://bluebikes.com/data-license-agreement) for non-commercial analysis;
  The daily CSVs (Oct 7 to Dec 3) are included in `data/raw/bu-logs/`.

## Limitations
- The model doesn't see rebalancing trucks that move bikes between stations.
- Predictions are same-day only (up to midnight tonight). Within the day, an
  unexpected truck visit can still make a prediction wrong, most often at busy hubs.
- Station-count history (what Part 4 checks our predictions against) covers only
  ~8 weeks (mostly October–November), so a few unusual days (a warm evening, a game,
  a holiday week) can move the accuracy results noticeably. Fall and early-winter
  patterns may also differ from mid-winter.
