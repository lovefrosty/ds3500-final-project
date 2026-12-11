# 🚲 Bluebikes Availability

**Will there be a bike when I get there? Will there be a dock?**
Pick a Bluebikes station and a time later today, and the app estimates your chance of
finding a bike to ride and an empty dock to park in.

It starts from the live station feed (how many bikes are there now), adds and removes
the rides we expect from five months of Bluebikes trip history (how many bikes usually
leave and arrive at that station at that hour), and simulates the time until you
arrive 2,000 times:

> **live count ± expected rides = your chance**

**Predictions are same-day only: from now until midnight tonight (Boston time).**
See "Why we only predict the same day" below.

Streamlit → HTTP → FastAPI → SQLite. The model is a table in the database, built with
one SQL query.

## The app
The app is laid out like a phone app: on a laptop it shows in a phone frame in the
middle of the window; on a phone it fills the screen. A tab bar at the bottom switches
between four screens.

| Screen | What you do | What you see |
|---|---|---|
| **Home** | Tap "Check a station", or one of the screen cards | What the app does, the formula, and how many stations are live |
| **Explore** (Part 1) | Pick a station | Bikes (classic and e-bikes), empty docks and capacity right now, with a warning if the station isn't renting or returning |
| **Availability** (Parts 2 + 3) | Pick a station and a time later today | % chance of a bike and % chance of an empty dock, the bikes and docks there now, and the expected rides per hour behind the numbers |
| **Accuracy** (Part 4) | Pick a station (or all), how far ahead, and bike or dock | How often our past % chances were right, compared with a simple baseline |

Chances are shown as whole percents but never as 100% or 0%, since nothing is certain:
those show as **99.9%** and **<1%**.

## Results
We tested the app on 8 weeks of real station counts (Oct 7 – Dec 3, 2026): 608,028 past
moments across about 590 stations, each predicted the way the app would, then checked
against what really happened. Scores are how far off our % chances were, on average
(the Brier score). **Lower is better.** The baseline guesses "what you see now is what
you'll get".

| | Our score | Baseline | Really had one |
|---|---|---|---|
| Chance of a bike | **0.037** | 0.065 | 94% of the time |
| Chance of an empty dock | **0.030** | 0.051 | 95% of the time |

Chance of a bike, by how far ahead:

| How far ahead | 30 min | 1 h | 3 h | 6 h | 12 h |
|---|---|---|---|---|---|
| Our score | **0.024** | **0.030** | **0.043** | **0.051** | **0.051** |
| Baseline | 0.033 | 0.045 | 0.078 | 0.101 | 0.112 |

- **We beat the baseline at every horizon,** for bikes and docks, and the gap grows the
  further ahead you look.
- **Busy stations are harder:** a bike score of 0.052 at the busier half of stations vs.
  0.022 at the quieter half. Busy hubs get more rebalancing trucks, which the model can't see.
- **The % chances can be trusted:** when we said 70–80%, there was a bike 77% of the
  time; 80–90% came true 88% of the time. The one weak spot is very low chances: when we
  said under 10% (4% on average), there was a bike 12% of the time.

The Accuracy screen shows all of this, for any station and horizon.

## Team and features
| Part | Feature | Owner | Test |
|---|---|---|---|
| 0 | Data foundation: station list, station-count history (BU log import), trip-history pipeline | Kai | `tests/test_trips.py`, `tests/test_gbfs_and_db.py` |
| 1 | Station Explorer: live bikes/docks for any station (the live count Part 3 starts from) | Kai | `tests/test_explorer.py` |
| 2 | Demand model: how many bikes leave and arrive, by station and hour | Arnav | `tests/test_forecast.py` |
| 3 | Availability: % chance of finding a bike / a dock, later today | Paddy | `tests/test_availability.py` |
| 4 | Accuracy check: are our % chances right? | Khanh | `tests/test_accuracy.py` |
| All | Phone-app look, home screen, demo | Everyone | n/a |

## What each feature does
Each feature has its own API endpoint, test and Streamlit screen, except Part 2: its
forecast is shown on the Availability screen (Part 3), since
live count ± expected rides = the prediction.

### Part 1: Station Explorer (Kai)
**User:** picks a station → sees bikes, e-bikes and empty docks right now.
- Live counts: one download of the GBFS feed covers every station; it's cached 60 s.
- The lookup is a plain function, `bluebike.live.get_live_status(conn, station_id)`,
  so Part 3 gets its starting count from the same cache (called directly, not over HTTP).
- Endpoint: `GET /stations/{id}/status`

### Part 2: Demand model (Arnav)
**User:** sees the expected rides leaving and arriving per hour on the Availability
screen (Part 3), next to the % chances they produce.
- **The model:** for each station, day of week and hour, the average number of bikes
  that left and arrived in that hour (e.g. MIT, Tuesdays, 8am: 10.1 leaving, 15.9
  arriving). A station with no history gets the average of all stations.
  Built with one SQL query from `hourly_flows` into the `rate_model` table
  (`python scripts/train_model.py`, ~3 s).
- **Trained on trips before Oct 7, 2026,** so Part 4 can test it on Oct 7 – Dec 3
  without the model having seen those weeks.
- **Beats a simple baseline** (each station's overall average: the same number for every
  hour of every day). `train_model.py` trains on everything before Sep 1, predicts
  Sep 1 – Oct 6, and prints both errors side by side. There is no September trip file
  upstream, so that test is really Oct 1 – 6. On a fresh build the model is off by
  0.89 bikes an hour where the baseline is off by 1.26 (arrivals: 0.88 vs 1.28).
- Provides `predict_rates(station_id, target_dt)` for Part 3.
- Endpoint: `GET /forecast` (expected departures and arrivals for each hour of a day)

### Part 3: Availability (Paddy)
**User:** picks a station and a time **later today** → sees % chance of finding a bike and % chance of finding a dock.
- Starts from the live count (Part 1's lookup), applies Part 2's rates for the
  minutes until the target time, simulates 2,000 times, and reports the share of
  runs with ≥ 1 bike and ≥ 1 empty dock.
- **Same day only:** the target time must be after now and before midnight tonight
  (Boston time). Anything else returns a clear error (HTTP 422), e.g.
  "We can only predict up to midnight tonight." No historical fallback.
- Saves every prediction to the `predictions` table (a log only; no part reads it, see Part 4).
- The simulation is a plain function in `bluebike/simulate.py`, so Part 4 reuses it.
- Endpoint: `GET /availability`

### Part 4: Accuracy check (Khanh)
**User:** picks a station (or all), a time horizon (30 min, 1, 3, 6 or 12 hours) and
bike or dock → sees how accurate our % chances have been (see "Results" above).
- **Backtest on our 8 weeks of snapshots:** pick past moments (every 3 hours from 6am
  to 9pm), use the snapshot at that moment as the "live" count, run Part 3's simulation
  with Part 2's rates, then check the snapshot at the target time: was there really a
  bike? A dock?
- Same rule as the app: the target time is always on the same day as the start
  moment (before midnight).
- Reports results by horizon and by **busy vs. quiet stations** ("busy" = the busier
  half of stations by average trips per hour).
- Shows a calibration chart and table: "When we said 70–80%, there was a bike 77% of the time."
- Compares against a simple baseline ("there's a bike now, so there'll be one later")
  to show that the model adds something.
- Saves backtest results to the `backtest_results` table, with what really happened and the baseline guess.
- Endpoints: `GET /accuracy`, `GET /accuracy/summary`
- **Tests** (`tests/test_accuracy.py`, 23 tests): finding the snapshot closest to a time (and gaps in the data), the midnight rule in Boston time (including daylight saving), the baseline guess, the backtest itself
  (skips data gaps, past-midnight targets and out-of-service stations, and measures from the snapshot actually used), saving results without duplicates, the score and calibration math, the summary by horizon and busy vs. quiet, and both endpoints (normal requests, 404 and 422 errors, and the "backtest not run yet" case).
- **Why not the `predictions` table?** Those are live predictions about later today, and our station-count history stops on Dec 3, so there's nothing to check them against. Part 4 remakes past predictions exactly the way the app does instead.
- **What it tells you:** how good the model was on 8 past weeks it never saw. It can't grade today's predictions, but they come from the same code, so it's our best guide to how far to trust them.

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
low, and the formula (live count ± riders arriving and leaving) holds up. The
backtest confirms it: we beat the baseline even 12 hours ahead.

See **[CONTRACTS.md](CONTRACTS.md)** for the shared tables, function signatures and endpoints.

## Setup
Requires Python 3.10+. Run every command below from this `BlueBike` folder.
```bash
python -m venv .venv && source .venv/bin/activate   # optional but recommended
pip install -r requirements.txt
```

## Getting the data
**Quick start:** `data/sample.db` is in the repo (20 busiest stations, one month).
Point everything at it:
```bash
export BLUEBIKE_DB=data/sample.db
```

**Full data** (`data/bluebikes.db`, about 600 MB, not in the repo):
```bash
python scripts/load_stations.py          # station list from the live feed
python scripts/build_flows.py 202605 202606 202607 202608 202610   # trips -> hourly_flows
                                         # (name the months; 202609 does not exist upstream)
python scripts/import_bu_logs.py --start 2026-10-07 --end 2026-12-03   # station-count history
python scripts/train_model.py            # builds the rate_model table (~3 s)
```
- Trip files come from https://s3.amazonaws.com/hubway-data/ (`YYYYMM-bluebikes-tripdata.zip`)
  and are cached in `data/raw/`. Pick months: `python scripts/build_flows.py 202510 202511`.
- The station-count history is ~10-minute snapshots of every station logged by a BU BA780 team
  ([AdhamKhouly/bluebikes-logger](https://github.com/AdhamKhouly/bluebikes-logger),
  from the [Running on Empty](https://github.com/qigrace-ui/bluebikes-running-on-empty) project).
  The daily CSVs are in the repo (`data/raw/bu-logs/`), so the import doesn't download them.
  **Oct 7 – Dec 3 is our fixed snapshot dataset; we are not collecting more.**
  Coverage is near-complete from Oct 7 to about Nov 22 and thinner after that.
- `python scripts/make_sample_db.py` rebuilds `data/sample.db` from the full database.

## Run the app
Once per database (and again after the model or data changes), compute the accuracy
results for the Accuracy screen. Use the same `BLUEBIKE_DB` as the API:
```bash
python scripts/run_backtest.py       # about 1 minute on sample.db, ~20 minutes on the full data
```
Then two terminals, both in this `BlueBike` folder:
```bash
python3 -m uvicorn api.main:app --port 8000   # API at http://127.0.0.1:8000 (docs at /docs)
python3 -m streamlit run app/Home.py          # app at http://localhost:8501
```
Start Streamlit from the `BlueBike` folder, or it won't find `.streamlit/config.toml`
and the app loses its colors and fonts.

The Accuracy screen keeps each answer for 10 minutes, so after rerunning the backtest,
restart Streamlit (or wait) to see the new results.

## Project layout
```
api/            FastAPI app: one router file per feature (api/routers/)
app/            Streamlit app
  Home.py         app shell: phone frame, top bar, bottom tabs, home screen
  style.css       phone layout and cards (colors and fonts: .streamlit/config.toml)
  api_client.py   how the pages call the API
  pages/          one file per screen; no styling code of their own
bluebike/       the logic: live feed, model, simulation, accuracy check, database
scripts/        build the database, the model and the backtest results
db/schema.sql   every table
tests/          pytest tests, one file per part
data/           sample.db (in the repo), bluebikes.db and raw downloads (not in the repo)
```

## Tests
```bash
pytest          # 75 tests
```

## Data sources
- Bluebikes trip history and station data: https://bluebikes.com/system-data
- Live station status (GBFS): https://gbfs.bluebikes.com/gbfs/gbfs.json
- Historical station status, Oct 7 – Dec 3, 2026: logged by Adham Elkhouly and the BU BA780
  "Running on Empty" team, https://github.com/AdhamKhouly/bluebikes-logger.
  The daily CSVs are included in `data/raw/bu-logs/`.
- Bluebikes data is used under the Bluebikes Data License Agreement
  (https://bluebikes.com/data-license-agreement) for non-commercial analysis.

## Limitations
- The model doesn't see rebalancing trucks that move bikes between stations.
- Predictions are same-day only (up to midnight tonight). Within the day, an
  unexpected truck visit can still make a prediction wrong, most often at busy hubs.
- Very low chances run a little low: when we say under 10%, it happens about 12% of the time.
- Station-count history (what Part 4 checks our predictions against) covers only
  ~8 weeks (mostly October–November), so a few unusual days (a warm evening, a game,
  a holiday week) can move the accuracy results noticeably. Fall and early-winter
  patterns may also differ from mid-winter.

## What we would try next
- **Month, weather, events.** The model knows the station, the day of week and the hour.
  It does not know the season, the weather, or that there is a game on, and all three
  move demand. Adding a month term is the cheapest next step; weather needs another data
  source.
- **Flows between stations.** Right now every station is predicted on its own. But an
  arrival at one station is a departure from another, ten or twenty minutes earlier, so
  stations are not independent. The raw trip files have the start station, end station
  and both times, so a station-to-station model (how many people ride from A to B at this
  hour, and how long it takes) is measurable from data we already have.
- **A curve instead of one time.** Show the chance every 15 minutes up to midnight, so
  someone can choose when to leave instead of guessing their arrival time.
- **Trucks.** Detect truck visits from the snapshot jumps and either model them or report
  accuracy separately for the stations that get restocked.

