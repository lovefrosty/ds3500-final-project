# 🧾 Personal Inflation

**The official inflation rate is an average for the whole country. What's yours?**

Prices don't all rise at the same speed, so how much your cost of living has gone up
depends on what you spend money on. This app uses official price data from the
U.S. Bureau of Labor Statistics to show which prices rose the most, work out a
personal inflation rate from your own spending, show what money from a past year is
worth today, and compare Boston with the U.S. as a whole.

Streamlit → HTTP → FastAPI → cache → SQLite. Track: **Interactive Visualization**.

## Team and features

| Part | Feature | Owner | Branch | Test |
|---|---|---|---|---|
| 0 | Data foundation: FRED download, cleaning pipeline, SQLite storage, cache, shared endpoints | Khanh | `main` | `tests/test_pipeline.py`, `tests/test_api_series.py` |
| 1 | Category explorer: which prices rose the most since a year you pick | _TBD_ | `feature/explorer` | `tests/test_explorer.py` |
| 2 | My inflation: your personal rate from your spending, with saved profiles | _TBD_ | `feature/my-inflation` | `tests/test_personal.py` |
| 3 | Purchasing power: what money from a past year is worth now | _TBD_ | `feature/purchasing-power` | `tests/test_purchasing.py` |
| 4 | Boston vs U.S.: Boston's inflation next to the national rate | _TBD_ | `feature/boston` | `tests/test_boston.py` |

See **[PLAN.md](PLAN.md)** for the full plan and **[CONTRACTS.md](CONTRACTS.md)** for the shared tables, functions and endpoints.

## Setup

Requires Python 3.10+. Run everything from the `PersonalInflation/` folder.

```bash
python -m venv venv
venv\Scripts\activate          # Windows (PowerShell)
source venv/bin/activate       # Mac
pip install -r requirements.txt
```

## Getting the data

```bash
python scripts/download_data.py   # once, needs internet: saves data/raw/*.csv
python scripts/load_data.py       # cleans the files and builds data/inflation.db
```

`data/raw/` is committed to the repo, so teammates only need to run `load_data.py`.
If a download fails, open `https://fred.stlouisfed.org/series/<FRED_ID>`, click
**Download → CSV**, and save the file as `data/raw/<FRED_ID>.csv`. The IDs are in `config/config.yaml`.

`load_data.py` prints a cleaning report for each series (rows loaded, non-numbers,
duplicates, missing, rows before 1990, outliers, rows kept), like MP1's report.

## Run the app

Two terminals, both in the `PersonalInflation/` folder:

```bash
uvicorn api.main:app --reload     # API at http://127.0.0.1:8000 (try it at /docs)
streamlit run app/Home.py         # app at http://localhost:8501
```

## Tests

```bash
pytest
```

The tests build a temporary database with made-up prices, so they run without the
real data and never touch `data/inflation.db`.

## Caching

The API keeps recent answers in a response cache (`inflation/cache.py`, built on
fakeredis like MP3).

- **What is cached:** the response of every GET endpoint that reads price data
  (`/series/{key}/prices`, `/explorer`, `/purchasing-power`, `/boston-vs-us`) and the
  list of saved profiles (`/profiles`).
- **Cache keys:** the endpoint name plus every parameter that changes the answer, e.g.
  `prices:end_year=2021&series=rent&start_year=2020`. Asking the same question again
  returns the saved answer without reading the database.
- **Expiry:** price data never changes while the app runs, so these answers expire after
  600 seconds (`cache.ttl_seconds` in `config/config.yaml`).
- **Invalidation:** the list of profiles changes when someone saves one, so saving a
  profile deletes every cached `profiles` answer.

## Data sources

- Consumer Price Index for All Urban Consumers (CPI-U), U.S. Bureau of Labor Statistics,
  downloaded from FRED, Federal Reserve Bank of St. Louis: https://fred.stlouisfed.org.
  Series IDs are listed in `config/config.yaml`.

## Limitations

- Category prices are national averages. Boston only has an all-items index, so the
  personal rate uses U.S. category prices even for Boston users.
- The personal rate uses seven spending categories, so it's an approximation of a real budget.
- The official index adjusts for quality changes and reflects what the average household
  buys, so it can differ from what a single person notices at the store.
- Boston is published every other month, so Boston-vs-U.S. compares only those months.
- October 2025 is missing for most series because BLS couldn't collect prices during the
  2025 government shutdown, so 2025's yearly average uses 11 months.
- The data isn't seasonally adjusted, so we only compare whole-year averages or the same
  month a year apart.
