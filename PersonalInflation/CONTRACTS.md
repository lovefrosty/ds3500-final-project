# Team Contracts

These are the agreements that let all four of us build at the same time.
**If you need to change one, tell the group first.**

## 1. Series keys

Everywhere in the database and the API, a series is identified by its **key**, not its FRED ID.

| key | Name shown to users | kind | region | FRED ID |
|---|---|---|---|---|
| `all_items` | All items (U.S.) | all_items | US | CPIAUCNS |
| `boston_all_items` | All items (Boston) | all_items | Boston | CUURA103SA0 |
| `rent` | Rent | category | US | CUUR0000SEHA |
| `groceries` | Groceries | category | US | CUUR0000SAF11 |
| `eating_out` | Eating out | category | US | CUUR0000SEFV |
| `gasoline` | Gasoline | category | US | CUUR0000SETB01 |
| `electricity` | Electricity | category | US | CUUR0000SEHF01 |
| `airfare` | Airline fares | category | US | CUUR0000SETG01 |
| `tuition` | Tuition and school fees | category | US | CUUR0000SEEB |

- `kind = "category"` is one type of spending. Parts 1 and 2 only accept these.
- `kind = "all_items"` is overall inflation: `all_items` is the official U.S. number, `boston_all_items` is Boston's.
- Boston is published **every other month** (odd months only). FRED marks the other months with `"."`, and the loader removes them.

## 2. Database (SQLite, `data/inflation.db`; full schema in `db/schema.sql`)

| Table | Filled by | Used by | Columns |
|---|---|---|---|
| `series` | Part 0 (`scripts/load_data.py`) | everyone | series_key, fred_id, name, kind, region |
| `prices` | Part 0 (`scripts/load_data.py`) | everyone | series_key, date, value |
| `profiles` | Part 2 | Part 2 | profile_id, name, spending_json, created_at |

- `date` is the first day of the month, `'YYYY-MM-DD'`. `value` is the price index (1982-84 = 100), not seasonally adjusted.
- Every series starts in 1990 (`keep_from_year` in `config/config.yaml`).
- Always open the database with `inflation.db.get_connection()` (in API routes: `Depends(get_db)`).

## 3. Shared Python functions (Part 0, done)

```python
from inflation.storage import PriceStorage
storage = PriceStorage(conn)
storage.list_series()                              # [{key, fred_id, name, kind, region, first_date, last_date, points}]
storage.get_series(key)                            # {key, fred_id, name, kind, region}, or None if unknown
storage.get_prices(key, start_year=None, end_year=None)   # DataFrame: date (datetime), value

from inflation.analysis import annual_average, yoy_inflation, percent_change
annual_average(df)       # DataFrame: year, value, months (full years only)
yoy_inflation(df)        # DataFrame: date, value, yoy_pct (vs the same month a year earlier)
percent_change(a, b)     # (b / a - 1) * 100
```

Rule of thumb: for "from year A to year B" (Parts 1, 2, 3) use **annual averages**.
For "compared with a year ago" (Part 4) use **yoy_inflation**.

## 4. Cache (`inflation/cache.py`, required for our track)

- Every GET endpoint that reads prices caches its response. Copy the pattern in `api/routers/series.py`.
- The key must include **every parameter that changes the answer**: `cache.make_key(prefix, {name: value, ...})`.
- Prefixes: `prices` (Part 0), `explorer` (Part 1), `profiles` (Part 2), `purchasing` (Part 3), `boston` (Part 4).
- **Expiry (TTL):** price data doesn't change while the app runs, so responses expire after `cache.ttl_seconds` in `config.yaml` (600 seconds).
- **Invalidation:** after saving a profile, Part 2 calls `cache.invalidate("profiles")`.
- Only cache successful answers: raise any error before calling `cache.set()`.

## 5. API endpoints (one router file each)

| Endpoint | Owner | File | Status |
|---|---|---|---|
| `GET /health`, `GET /series`, `GET /series/{key}/prices` | Part 0 | `api/routers/series.py` | done |
| `GET /explorer` | Part 1 | `api/routers/explorer.py` | TODO |
| `POST /personal-inflation`, `POST /profiles`, `GET /profiles` | Part 2 | `api/routers/personal.py` | TODO |
| `GET /purchasing-power` | Part 3 | `api/routers/purchasing.py` | TODO |
| `GET /boston-vs-us` | Part 4 | `api/routers/boston.py` | TODO |

Each TODO endpoint already exists with its parameters and returns `501` until it's built, so it already shows up in `/docs`.
**The exact JSON each one returns is in the docstring at the top of its router file.**

Error codes we all use:

| Code | When |
|---|---|
| 400 | The input has the right types but doesn't make sense (start year after end year, negative spending, a year with no data) |
| 404 | Unknown series key |
| 409 | Profile name already taken (Part 2) |
| 422 | Wrong type or outside the allowed range. FastAPI does this for us from `Query(...)` limits and Pydantic models |
| 500 | Anything unexpected. Handled once in `api/main.py`, which logs the full traceback |

## 6. Files each person owns

| Part | API | Page | Test | Also |
|---|---|---|---|---|
| 0 Data foundation | `series.py`, `api/deps.py`, `api/main.py` | `app/Home.py`, `app/api_client.py` | `test_pipeline.py`, `test_api_series.py` | `inflation/`, `scripts/`, `config/`, `db/` |
| 1 Category explorer | `explorer.py` | `pages/1_Category_Explorer.py` | `tests/test_explorer.py` | |
| 2 My inflation | `personal.py` | `pages/2_My_Inflation.py` | `tests/test_personal.py` | `ProfileStorage` in `inflation/storage.py` |
| 3 Purchasing power | `purchasing.py` | `pages/3_Purchasing_Power.py` | `tests/test_purchasing.py` | |
| 4 Boston vs U.S. | `boston.py` | `pages/4_Boston_vs_US.py` | `tests/test_boston.py` | |

Only edit the files you own. A change to a shared file (`inflation/`, `api/main.py`, this file) goes in its own small PR after telling the group.

## 7. Test data

The `client` fixture in `tests/conftest.py` gives every test a fresh temporary database with made-up prices.
Each year has the same value in every month, so the answers are easy to check by hand.

| key | 2019 | 2020 | 2021 | months |
|---|---|---|---|---|
| `all_items` | 100 | 102 | 105 | every month |
| `boston_all_items` | 100 | 103 | 106 | odd months only |
| `rent` | 100 | 104 | 110 | every month |
| `groceries` | 100 | 101 | 104 | every month |
| `gasoline` | 100 | 90 | 120 | every month |

## 8. Expected answers for your tests

These were worked out from the table above. Compare decimals with `pytest.approx(...)`.

- **Part 1:** `GET /explorer?keys=rent&keys=groceries&keys=gasoline&start_year=2019&end_year=2021`
  ranking is gasoline 20.0, rent 10.0, groceries 4.0. Rent's points are 100.0, 104.0, 110.0.
- **Part 2:** `POST /personal-inflation` with `{"spending": {"rent": 600, "groceries": 600}, "start_year": 2019, "end_year": 2021}`
  gives personal 7.0, official 5.0, difference 2.0. Rent's breakdown: share 50.0, change 10.0, contribution 5.0.
- **Part 3:** `GET /purchasing-power?amount=100&from_year=2019&to_year=2021`
  gives equivalent 105.0, change 5.0, and points 100.0, 102.0, 105.0.
- **Part 4:** `GET /boston-vs-us?start_year=2020&end_year=2021`
  compares 12 points (odd months only). The first, 2020-01-01, is Boston 3.0, U.S. 2.0, gap 1.0.
  Summary: Boston average 2.96, U.S. average 2.47, Boston higher in 6.

## 9. Git workflow

1. `git checkout main` then `git pull`
2. `git checkout -b feature/<your-part>`: `feature/explorer`, `feature/my-inflation`, `feature/purchasing-power`, `feature/boston`
3. Commit and push often.
4. When your endpoint, test and page work, open a PR into `main`. Your review partner (PLAN.md) reviews it.
5. Reviewers run `pytest` and open the page locally before approving.
