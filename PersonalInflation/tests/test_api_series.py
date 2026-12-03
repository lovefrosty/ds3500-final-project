"""Part 0 tests: the shared endpoints, storage and cache."""


def test_health_reports_loaded_rows(client):
    response = client.get("/health")
    assert response.status_code == 200
    # 4 monthly series x 36 months + Boston 18 months
    assert response.json() == {"status": "ok", "price_rows": 4 * 36 + 18}


def test_list_series(client):
    response = client.get("/series")
    assert response.status_code == 200
    keys = {row["key"] for row in response.json()}
    assert keys == {"all_items", "boston_all_items", "rent", "groceries", "gasoline"}


def test_prices_filtered_by_year(client):
    response = client.get("/series/rent/prices", params={"start_year": 2020, "end_year": 2020})
    assert response.status_code == 200
    points = response.json()["points"]
    assert len(points) == 12
    assert points[0] == {"date": "2020-01-01", "value": 104.0}


def test_unknown_series_is_404(client):
    response = client.get("/series/pizza/prices")
    assert response.status_code == 404


def test_start_after_end_is_400(client):
    response = client.get("/series/rent/prices", params={"start_year": 2021, "end_year": 2019})
    assert response.status_code == 400


def test_year_out_of_range_is_422(client):
    response = client.get("/series/rent/prices", params={"start_year": 1500})
    assert response.status_code == 422


def test_prices_are_cached(client):
    from api.deps import cache

    params = {"start_year": 2020, "end_year": 2021}
    key = cache.make_key("prices", {"series": "rent", "start_year": 2020, "end_year": 2021})
    assert cache.get(key) is None           # nothing saved yet

    first = client.get("/series/rent/prices", params=params)
    assert cache.get(key) == first.json()   # saved after the first request

    second = client.get("/series/rent/prices", params=params)
    assert second.json() == first.json()    # second request served from the cache


def test_cache_key_ignores_list_order():
    from inflation.cache import ResponseCache

    cache = ResponseCache()
    key_a = cache.make_key("explorer", {"keys": ["rent", "gasoline"], "start_year": 2000})
    key_b = cache.make_key("explorer", {"keys": ["gasoline", "rent"], "start_year": 2000})
    assert key_a == key_b
