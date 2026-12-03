"""The FastAPI app. Run from the PersonalInflation/ folder:

    uvicorn api.main:app --reload

Then open http://127.0.0.1:8000/docs to try every endpoint.
"""
import logging
import time

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from api.routers import boston, explorer, personal, purchasing, series

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger(__name__)

app = FastAPI(title="Personal Inflation API", version="0.1.0")


@app.middleware("http")
async def log_requests(request: Request, call_next):
    """Log every request with its status code and how long it took (from MP2)."""
    start = time.perf_counter()
    response = await call_next(request)
    duration_ms = (time.perf_counter() - start) * 1000
    logger.info(
        f"{request.method} {request.url.path} -> {response.status_code} ({duration_ms:.1f} ms)"
    )
    return response


@app.exception_handler(Exception)
async def handle_unexpected_error(request: Request, exc: Exception):
    """Any error we didn't plan for becomes a clean 500 response (from MP2).

    exc_info=exc writes the full traceback to the log, so we can debug it,
    while the user only sees a short message.
    """
    logger.error(f"Unexpected error on {request.method} {request.url.path}", exc_info=exc)
    return JSONResponse(status_code=500, content={"detail": "Internal server error"})


# Each part has its own router file, so nobody edits someone else's file.
app.include_router(series.router)      # Part 0 (done)
app.include_router(explorer.router)    # Part 1
app.include_router(personal.router)    # Part 2
app.include_router(purchasing.router)  # Part 3
app.include_router(boston.router)      # Part 4
