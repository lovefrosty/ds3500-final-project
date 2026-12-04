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
| 0 | Data foundation: station list, station-count history (BU log import), trip-history pipeline | Kai | `main` | `tests/test_trips.py`, `tests/test_gbfs_and_db.py` |
| 1 | Station Explorer: live bikes/docks + how often a station runs empty/full | Kai | `feature/station-explorer` | `tests/test_explorer.py` |
| 2 | Demand model: how many bikes leave and arrive, by station and hour | _TBD_ | `feature/forecast` | `tests/test_forecast.py` |
| 3 | Availability: % chance of finding a bike / a dock | _TBD_ | `feature/availability` | `tests/test_availability.py` |
| 4 | Accuracy check: are our % chances right? | _TBD_ | `feature/accuracy` | `tests/test_accuracy.py` |
| All | Final polish: consistent look, home page, demo prep | Everyone | short branches off `main` | n/a |

## What each feature does
Each feature has its own API endpoint, Streamlit page, test, branch and PR.

### Part 1: Station Explorer (Kai)
**User:** picks a station → sees bikes and docks right now, plus heatmaps of how
often it's empty or full by day of week and hour.
- Live counts: one call to the GBFS feed per request, cached ~60 s.
- Empty/full rates: from `status_snapshots` (see "How we measure..." below).
- Endpoints: `GET /stations/{id}/status`, `GET /stations/{id}/empty-rates`

### Part 2: Demand model (Arnav)
**User:** picks a station and a date → sees expected departures and arrivals for each hour.
- Trained on `hourly_flows` (trip history).
- **Train on trips before Oct 7, 2026** so Part 4 can test on Oct 7 – Dec 3
  without the model having seen those weeks.
- Must beat a simple baseline: the historical average for that station, day of week and hour.
- Provides `predict_rates(station_id, target_dt)` for Part 3.
- Endpoint: `GET /forecast`

### Part 3: Availability (Patty)
**User:** picks a station and a time → sees % chance of finding a bike and % chance of finding a dock.
- Starts from the live count (Part 1's lookup), applies Part 2's rates for the
  minutes until the target time, simulates many times, reports the share of
  runs with ≥ 1 bike and ≥ 1 empty dock.
- More than ~3 hours out: uses Part 1's empty/full rate for that day and hour instead.
- Saves every prediction to the `predictions` table.
- Puts the simulation in `bluebike/simulate.py` as a plain function so Part 4 can reuse it.
- Endpoint: `GET /availability`

### Part 4: Accuracy check
**User:** picks a station (or all) and a time horizon (15 / 30 / 60 min) → sees how
accurate our % chances have been.
- **Backtest on our 8 weeks of snapshots:** pick past moments, use the snapshot at
  that moment as the "live" count, run Part 3's simulation with Part 2's rates,
  then check the snapshot at the target time: was there really a bike? A dock?
- Shows a calibration table/chart: "When we said 70–80%, there was a bike 74% of the time."
- Compares against a simple baseline ("there's a bike now, so there'll be one later")
  to show whether the model adds anything.
- Saves backtest results to `predictions` with `method = 'backtest'`.
- Endpoints: `GET /accuracy`, `GET /accuracy/summary`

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

## How we measure "how often a station runs empty or full"
We don't have a year of station counts. Bluebikes only publishes the *current*
count, so our history is the snapshots in `status_snapshots`: about **8 weeks**
(Oct 7 – Dec 3, from the BU team's log; fixed, not updated).
That's enough to see each day of the week 6–9 times.

**Method: same day of week, same hour, averaged over past weeks.**
"Wednesday at 7am" = every snapshot taken on a past Wednesday between 7:00 and 7:59.

1. **Empty** = `bikes == 0`. **Full** = `docks == 0`.
2. **Only count snapshots when the station is open** (`is_renting = 1` and
   `is_returning = 1`); a station closed for repairs isn't "empty."
3. **Convert UTC to Boston time before taking the day and hour.** Snapshots are
   stored in UTC, and daylight saving ended Nov 1 mid-dataset.
4. **Empty rate** = empty snapshots ÷ all snapshots for that day of week and hour.
   Same for full rate.
5. **Leave out holidays** (Oct 12, Nov 26, Nov 27); they behave like weekends.
6. **Count days, not snapshots.** Report "based on 7 Wednesdays." Snapshots 10 minutes
   apart on the same day aren't independent, so days are the real sample size.
7. **Fall back when data is thin.** If a day-and-hour has fewer than **4 days** of data
   (the BU log has some gaps), use all weekdays (or all weekends) at that hour
   instead, and say so in the result.

Example (Center Plaza, Government Center): empty 84% of Sundays at 7am but 0% of
Tuesdays; empty 66% of Thursdays at 6pm vs. 9% of Mondays. Day of week matters.

**Where it's used**
- **Part 1** returns all 7 days × 24 hours for a station from
  `GET /stations/{id}/empty-rates` and shows them as heatmaps (day × hour).
- **Part 3** uses the same rate for that day and hour as its fallback when the
  target time is more than ~3 hours away and the live count no longer helps.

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
- Historical station status, Sept–Dec 2026: logged by Adham Elkhouly and the BU BA780
  "Running on Empty" team, https://github.com/AdhamKhouly/bluebikes-logger.
  Bluebikes data is used under the Bluebikes Data License Agreement
  (https://bluebikes.com/data-license-agreement) for non-commercial analysis;
  The daily CSVs (Oct 7 to Dec 3) are included in `data/raw/bu-logs/`.

## Limitations
- The model doesn't see rebalancing trucks that move bikes between stations.
- Predictions are most reliable within ~2–3 hours; further out we fall back to historical patterns.
- Station-count history covers only ~8 weeks (mostly October–November), so each
  day-of-week-and-hour rate rests on 6–9 days, and one unusual day (a warm evening,
  a game, a holiday week) can move it noticeably. Fall and early-winter patterns
  may also differ from mid-winter.
