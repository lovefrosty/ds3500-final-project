"""Things every endpoint can ask FastAPI for with Depends(...)."""
from inflation.cache import ResponseCache
from inflation.config import load_config
from inflation.db import get_connection

# One cache shared by the whole API
cache = ResponseCache(ttl_seconds=load_config()["cache"]["ttl_seconds"])


def get_db():
    """Give the endpoint its own database connection, then close it afterwards."""
    conn = get_connection()
    try:
        yield conn
    finally:
        conn.close()


def get_cache():
    """Give the endpoint the shared response cache."""
    return cache
