"""Part 1: Category explorer. "Which prices rose the most since a year I pick?"

TODO (Part 1): GET /explorer?keys=rent&keys=gasoline&start_year=2000&end_year=2025

    keys        1 to 7 category keys (repeat the parameter for each one)
    start_year  first year to compare (default 2000)
    end_year    last year (default: the latest full year in the data)

Response:
    {
      "start_year": 2019, "end_year": 2021,
      "series": [
        {"key": "rent", "name": "Rent",
         "points": [{"year": 2019, "index": 100.0}, {"year": 2020, "index": 104.0}, ...]}
      ],
      "ranking": [{"key": "gasoline", "name": "Gasoline", "change_pct": 20.0}, ...]
    }

Steps:
    1. 400 if start_year >= end_year or more than 7 keys.
       404 if a key is unknown or is not a category.
    2. Cache lookup with prefix "explorer" (copy the pattern in series.py).
    3. For each key: storage.get_prices() -> analysis.annual_average().
    4. Rebase so the start year = 100: index = value / start_year_value * 100.
       This puts every category on the same scale for one chart.
    5. ranking: percent_change(start value, end value), biggest increase first.
    6. 400 if a category has no data for start_year or end_year.
    7. cache.set(), return.

Test: tests/test_explorer.py (expected numbers are in CONTRACTS.md section 8).
"""
from fastapi import APIRouter, HTTPException, Query

router = APIRouter(tags=["explorer (Part 1)"])


@router.get("/explorer")
def explorer(
    keys: list[str] = Query(...),  # "..." means required
    start_year: int = Query(2000, ge=1990, le=2100),
    end_year: int | None = Query(None, ge=1990, le=2100),
):
    # TODO (Part 1): add conn=Depends(get_db) and cache=Depends(get_cache)
    # (see series.py), then replace this line with the steps above.
    raise HTTPException(status_code=501, detail="Not built yet (Part 1)")
