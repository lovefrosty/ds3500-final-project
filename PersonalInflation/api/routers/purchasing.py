"""Part 3: Purchasing power. "What is $100 from 2010 worth today?"

TODO (Part 3): GET /purchasing-power?amount=100&from_year=2010&to_year=2025&key=all_items

    amount     dollars, must be more than 0
    from_year  the year the money is from
    to_year    the year to convert it to (default: latest full year)
    key        which prices to use (default all_items; any series key works,
               so "tuition" answers "what does $100 of tuition from 2010 cost now?")

Response:
    {
      "key": "all_items", "name": "All items (U.S.)",
      "amount": 100.0, "from_year": 2019, "to_year": 2021,
      "equivalent_amount": 105.0,
      "change_pct": 5.0,
      "points": [{"year": 2019, "equivalent": 100.0},
                 {"year": 2020, "equivalent": 102.0},
                 {"year": 2021, "equivalent": 105.0}]
    }
    How it's calculated (annual averages from analysis.annual_average):
      equivalent in year Y = amount * value(Y) / value(from_year)
    "points" is every year between from_year and to_year, for a line chart.
    to_year may be earlier than from_year (going back in time also works).

Errors: 404 unknown key; 400 if a year has no data. amount <= 0 is a 422
from FastAPI automatically because of Query(gt=0).

Cache: prefix "purchasing" (copy the pattern in series.py).
Test: tests/test_purchasing.py (expected numbers are in CONTRACTS.md section 8).
"""
from fastapi import APIRouter, HTTPException, Query

router = APIRouter(tags=["purchasing power (Part 3)"])


@router.get("/purchasing-power")
def purchasing_power(
    amount: float = Query(..., gt=0),
    from_year: int = Query(..., ge=1990, le=2100),
    to_year: int | None = Query(None, ge=1990, le=2100),
    key: str = "all_items",
):
    # TODO (Part 3): add conn=Depends(get_db) and cache=Depends(get_cache),
    # then replace this line with the steps above.
    raise HTTPException(status_code=501, detail="Not built yet (Part 3)")
