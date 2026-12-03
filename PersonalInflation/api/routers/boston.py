"""Part 4: Boston vs U.S. "Is inflation worse in Boston than in the country?"

TODO (Part 4): GET /boston-vs-us?start_year=2015&end_year=2025&smooth=1

    start_year, end_year  the period to show (defaults 2015 and latest year)
    smooth                rolling average over this many data points (1 = off).
                          Smoothing makes the trend easier to read (the rolling
                          average from the 11/17 lecture).

Response:
    {
      "start_year": 2020, "end_year": 2021, "smooth": 1,
      "points": [
        {"date": "2020-01-01", "boston_yoy_pct": 3.0, "us_yoy_pct": 2.0, "gap_pct": 1.0}, ...
      ],
      "summary": {"boston_avg_pct": 2.96, "us_avg_pct": 2.47,
                  "points_compared": 12, "boston_higher_count": 6}
    }
    How it's calculated:
      1. get_prices() for "boston_all_items" and "all_items"
         (ask for one extra year before start_year, so January of
         start_year has a value from a year earlier to compare with)
      2. analysis.yoy_inflation() on each one
      3. Merge the two on date (inner join). Boston is published every other
         month, so only those months are compared.
      4. If smooth > 1: .rolling(smooth).mean() on both yoy columns, drop the
         first rows that have no average yet
      5. gap_pct = boston - us, then the summary numbers

Errors: 400 if start_year > end_year. smooth outside 1-12 is a 422 from
FastAPI automatically because of Query(ge=1, le=12).
Cache: prefix "boston" (copy the pattern in series.py).
Test: tests/test_boston.py (expected numbers are in CONTRACTS.md section 8).
"""
from fastapi import APIRouter, HTTPException, Query

router = APIRouter(tags=["Boston vs U.S. (Part 4)"])


@router.get("/boston-vs-us")
def boston_vs_us(
    start_year: int = Query(2015, ge=1991, le=2100),
    end_year: int | None = Query(None, ge=1991, le=2100),
    smooth: int = Query(1, ge=1, le=12),
):
    # TODO (Part 4): add conn=Depends(get_db) and cache=Depends(get_cache),
    # then replace this line with the steps above.
    raise HTTPException(status_code=501, detail="Not built yet (Part 4)")
