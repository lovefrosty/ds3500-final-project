# Personal Inflation: Project Plan

## The idea

**The question:** the official inflation rate is an average for the whole country.
How much have prices gone up for *you*, given what you actually spend money on?

A student who mostly pays rent, buys groceries and flies home twice a year has a
different inflation rate from the national number, and nobody tells them what it is.
This app works it out from official price data, and lets users explore why.

**Track:** Option 2, Interactive Visualization. **Team:** 4 people, so 4 new features.

## Why this project works for us

- **A demo moment everyone gets.** Type in a student budget and watch your personal rate
  land next to the official one. Everyone in the room has felt inflation, so the audience
  cares about the answer.
- **Easy, reliable data.** One free, official source (BLS price indexes via FRED), about
  3,800 rows in total, and it never changes. No API keys, no scraping, no live collector,
  no joining different datasets.
- **The foundation is already built.** Data download, cleaning, SQLite storage, cache,
  shared endpoints, a working home page and tests are done. Each feature has its endpoint,
  page and test file stubbed, with the exact response format and test answers written down.
- **It reuses what we learned in MP1-MP3**, so we can explain every line in the Q&A.

## The data

Nine monthly series from the Consumer Price Index (CPI-U). The full list with FRED IDs
is in `config/config.yaml` and CONTRACTS.md section 1.

- **Overall inflation:** all items for the U.S. (the official number) and for Boston.
- **Seven spending categories:** rent, groceries, eating out, gasoline, electricity,
  airline fares, tuition and school fees.

All series are an index (1982-84 = 100), monthly and **not seasonally adjusted**. We use the
unadjusted version for everything because Boston only exists that way, and because we only
compare whole years or the same month a year apart, where seasons cancel out.

Data details that come up in cleaning and make good presentation points:

- FRED writes `"."` for a month with no value. Boston is published every other month, so
  half its rows are `"."`, and MP1's numeric check plus missing-value removal handles them.
- **October 2025 is missing** for most series: BLS couldn't collect prices during the 2025
  government shutdown. The pipeline treats it like any other missing month, 2025's average
  uses 11 months, and October 2026 has no year-over-year value. A real-world data problem
  we can point to in the presentation.
- Every series is kept from 1990 on, so they all cover the same years.
- **Outlier removal is turned off on purpose.** Gas price spikes (2008, 2022) and the airfare
  crash in 2020 are real events. Removing them would delete the most interesting part of the data.

## How it fits together

```mermaid
flowchart LR
    FRED["FRED<br/>(BLS price data)"] -->|scripts/download_data.py| RAW["data/raw/*.csv"]
    RAW -->|"scripts/load_data.py<br/>load, validate, clean"| DB[("SQLite<br/>data/inflation.db")]
    UI["Streamlit pages"] -->|HTTP requests| API["FastAPI"]
    API -->|"1. check"| CACHE["Response cache<br/>(fakeredis)"]
    API -->|"2. on a miss"| DB
```

## What we reuse from MP1-MP3

| From | What it was | What it becomes here |
|---|---|---|
| MP1 | Load, validate, clean pipeline driven by `config.yaml`, with a cleaning report | `inflation/pipeline.py`: reads FRED CSVs, turns `"."` into missing values, removes duplicates and missing rows, optional IQR outliers (off). `scripts/load_data.py` prints the report |
| MP2 | FastAPI endpoints, Pydantic models, logging middleware, 400/404/422 errors, 500 handler, TestClient tests | `api/main.py` middleware and error handler; every router uses the same error codes; tests use TestClient |
| MP3 | SQLite storage class with SQL queries, temporary test database, fakeredis cache with TTL and invalidation | `inflation/storage.py` (`PriceStorage` with JOIN and GROUP BY), `tests/conftest.py` temporary database, `inflation/cache.py` (`ResponseCache`) |
| New | | Streamlit multipage app, year-over-year and annual-average calculations, one feature per person |

## The features

### Part 0: Data foundation (Khanh, done in this skeleton)

FRED download, cleaning pipeline, database, cache, shared endpoints (`/health`, `/series`,
`/series/{key}/prices`), Home page with a working chart, Part 0 tests. Part 0 isn't counted
as a feature, so Khanh also takes one of Parts 1-4.

### Part 1: Category explorer

- **Question:** "Since a year I pick, which prices rose the most?"
- **User does:** picks categories and a start/end year.
- **Sees:** one line chart with every category starting at 100 (so they share a scale), and a ranking.
- **Endpoint:** `GET /explorer`. **Difficulty:** easiest. Good first feature.

### Part 2: My inflation

- **Question:** "Given what I spend, what's my inflation rate?"
- **User does:** enters monthly spending per category and a period; can save and reload profiles.
- **Sees:** personal rate next to the official rate, and a bar chart of which category pushed it up most.
- **Endpoints:** `POST /personal-inflation`, `POST /profiles`, `GET /profiles`.
- **Difficulty:** hardest of the four (most inputs, plus saving to SQLite and cache invalidation). The headline feature of the demo.

### Part 3: Purchasing power

- **Question:** "What is $100 from 2010 worth today, overall or for something specific like tuition?"
- **User does:** enters an amount, two years and which prices to use.
- **Sees:** the equivalent amount, and a line showing how it grew year by year.
- **Endpoint:** `GET /purchasing-power`. **Difficulty:** easy.

### Part 4: Boston vs U.S.

- **Question:** "Is inflation worse in Boston than in the rest of the country?"
- **User does:** picks a period and how much smoothing to apply.
- **Sees:** Boston's and the U.S. year-over-year inflation on one chart, plus a summary
  ("Boston was higher in X of Y releases").
- **Endpoint:** `GET /boston-vs-us`. **Difficulty:** medium. Uses the rolling average from the 11/17 lecture.

The exact parameters, response JSON and step-by-step instructions are in the docstring at the
top of each router file. Expected test answers are in CONTRACTS.md section 8.

## Requirements checklist

| Requirement (project overview) | How we meet it | Where |
|---|---|---|
| Streamlit talks to FastAPI over HTTP | Every page calls the API through one helper | `app/api_client.py` |
| SQLite is part of the workflow | Every endpoint queries prices; Part 2 saves and reads profiles | `inflation/storage.py`, `db/schema.sql` |
| One integrated application | One multipage Streamlit app and one FastAPI app with a router per part | `app/`, `api/main.py` |
| Input validation | `Query` limits and Pydantic (422), logic checks (400), unknown keys (404) | each router |
| Error handling | Same error codes everywhere; unexpected errors become a logged 500; pages show the API's message | `api/main.py`, `app/api_client.py` |
| Tests for core functionality | Part 0 tests, plus at least one test per member for their feature | `tests/` |
| Caching: key includes the parameters | `cache.make_key(prefix, params)` | `inflation/cache.py` |
| Caching: repeated requests reuse the answer | Tested in `test_prices_are_cached` | `tests/test_api_series.py` |
| Caching: invalidation or TTL, explained | TTL for price data, invalidation for profiles, explained in the README | `config.yaml`, README |
| N new features for N members | Parts 1-4 | |
| Branch, PR and review per member | Feature branches and review pairs (below) | CONTRACTS.md section 9 |
| README: description, setup, tests, data, each member's feature and test | Template ready; owners fill in their row | `README.md` |


## Team workflow

- One branch per part, one PR per part into `main`.
- **Review pairs:** Part 1 and Part 2 review each other; Part 3 and Part 4 review each other.
  Part 0 changes are reviewed by anyone.
- Everyone only edits the files they own (CONTRACTS.md section 6), so PRs don't conflict.
- Build the endpoint and its test first and check it in `/docs`, then build the page.
  A working endpoint with a simple chart beats a beautiful page with a broken endpoint.

## Demo plan (about one minute per person)

1. **Category explorer:** "Since 2000, did rent, tuition or gas go up the most?" Pick the three, show the chart and the ranking.
2. **My inflation:** enter a realistic student budget for 2020 to the latest year, compare with the official rate, save it as a profile and load it back.
3. **Purchasing power:** "$100 in 2010 is worth how much today?" Then switch the prices to tuition.
4. **Boston vs U.S.:** show 2015 onward, point out the 2021-2023 surge, turn smoothing on and off.

Each person also shows one error case (for example a start year after the end year) to
show the validation, and explains one piece of their code.

## Risks and what we do about them

| Risk | Plan |
|---|---|
| A FRED series ID stops working | `download_data.py` names the failed ID; swap it in `config.yaml` or download that file by hand |
| Merge conflicts | Each part has its own files; shared files change only in small, announced PRs |
| Someone falls behind | Build the endpoint and test first, so a minimal version exists early; Part 0 owner helps |
| Demo laptop problems | The app runs fully offline once `data/raw/` is committed; we run the whole demo the day before |
