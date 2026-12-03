"""Part 0 (done): health check, list of series, and raw prices.

GET /series/{key}/prices is also the worked example of the cache pattern
that Parts 1, 3 and 4 copy.
"""
import sqlite3

from fastapi import APIRouter, Depends, HTTPException, Query

from api.deps import get_cache, get_db
from inflation.cache import ResponseCache
from inflation.storage import PriceStorage

router = APIRouter(tags=["series (Part 0)"])


@router.get("/health")
def health(conn: sqlite3.Connection = Depends(get_db)):
    """Is the API up, and is there data in the database?"""
    price_rows = conn.execute("SELECT COUNT(*) FROM prices").fetchone()[0]
    return {"status": "ok", "price_rows": price_rows}


@router.get("/series")
def list_series(conn: sqlite3.Connection = Depends(get_db)):
    """Every series: [{key, fred_id, name, kind, region, first_date, last_date, points}, ...]"""
    return PriceStorage(conn).list_series()


@router.get("/series/{series_key}/prices")
def series_prices(
    series_key: str,
    start_year: int | None = Query(None, ge=1900, le=2100),
    end_year: int | None = Query(None, ge=1900, le=2100),
    conn: sqlite3.Connection = Depends(get_db),
    cache: ResponseCache = Depends(get_cache),
):
    """Monthly prices for one series: {key, name, region, points: [{date, value}, ...]}"""
    # 1. Check inputs that FastAPI can't check by itself
    if start_year is not None and end_year is not None and start_year > end_year:
        raise HTTPException(status_code=400, detail="start_year must be less than or equal to end_year")

    # 2. Same question asked recently? Return the saved answer.
    cache_key = cache.make_key(
        "prices", {"series": series_key, "start_year": start_year, "end_year": end_year}
    )
    saved = cache.get(cache_key)
    if saved is not None:
        return saved

    # 3. Otherwise ask the database
    storage = PriceStorage(conn)
    info = storage.get_series(series_key)
    if info is None:
        raise HTTPException(status_code=404, detail=f"Unknown series '{series_key}'")

    df = storage.get_prices(series_key, start_year, end_year)
    points = []
    for date, value in zip(df["date"], df["value"]):
        points.append({"date": date.strftime("%Y-%m-%d"), "value": round(float(value), 3)})

    response = {"key": info["key"], "name": info["name"], "region": info["region"], "points": points}

    # 4. Save the answer for next time, then return it
    cache.set(cache_key, response)
    return response
