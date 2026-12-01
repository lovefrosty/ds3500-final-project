"""The model interface shared by Part 2 (builds it) and Part 3 (uses it).

CONTRACT (don't change the signature without telling the group):

    predict_rates(station_id: str, target_dt: datetime) -> tuple[float, float]
        Returns (departures_per_hour, arrivals_per_hour) expected at that
        station around that time. target_dt is Boston local time.

Until Part 2 saves a trained model to models/rate_model.pkl, this returns
fixed PLACEHOLDER numbers so Part 3 can build and test the simulation.
Part 2: replace the body of _predict_with_model() and keep the signature.
"""
from __future__ import annotations

import pickle
from datetime import datetime
from functools import lru_cache

from bluebike.config import MODELS_DIR

MODEL_PATH = MODELS_DIR / "rate_model.pkl"
PLACEHOLDER_RATES = (4.0, 2.0)  # (departures/hr, arrivals/hr)


@lru_cache(maxsize=1)
def load_model():
    """Load the trained model once; None if Part 2 hasn't saved one yet."""
    if not MODEL_PATH.exists():
        return None
    with open(MODEL_PATH, "rb") as f:
        return pickle.load(f)


def _predict_with_model(model, station_id: str, target_dt: datetime) -> tuple[float, float]:
    # TODO (Part 2): build the same features you trained on and call the model.
    raise NotImplementedError("Part 2: implement prediction with the trained model")


def predict_rates(station_id: str, target_dt: datetime) -> tuple[float, float]:
    model = load_model()
    if model is None:
        return PLACEHOLDER_RATES
    dep, arr = _predict_with_model(model, station_id, target_dt)
    return max(0.0, float(dep)), max(0.0, float(arr))
