"""Part 2: My inflation. "Given what I spend, how much have MY prices gone up?"

TODO (Part 2), three endpoints:

POST /personal-inflation
    Body: {"spending": {"rent": 1200, "groceries": 300}, "start_year": 2020, "end_year": 2025}
    Response:
    {
      "start_year": 2020, "end_year": 2025,
      "personal_change_pct": 7.0,      # your prices
      "official_change_pct": 5.0,      # the all_items series
      "difference_pct": 2.0,           # personal minus official
      "breakdown": [
        {"key": "rent", "name": "Rent", "share_pct": 50.0,
         "change_pct": 10.0, "contribution_pct": 5.0}, ...
      ]
    }
    How it's calculated:
      share = this category's spending / total spending
      change_pct = percent_change(annual average in start_year, in end_year)
      contribution_pct = share * change_pct
      personal_change_pct = sum of all contributions
    Errors: 400 if start_year >= end_year, if an amount is negative, if the
    total is 0, or if a key isn't a category (all_items keys aren't allowed).

POST /profiles      Body: {"name": "Student budget", "spending": {...}}
    -> 201 {"profile_id": 1, "name": "Student budget"}; 409 if the name is taken.
    After saving, call cache.invalidate("profiles") so GET /profiles is fresh.

GET /profiles       -> [{"profile_id", "name", "spending", "created_at"}, ...]
    Cache it with prefix "profiles". This is our example of INVALIDATION:
    the saved list changes when someone saves a profile.

Storage: fill in ProfileStorage in inflation/storage.py.
Test: tests/test_personal.py (expected numbers are in CONTRACTS.md section 8).
"""
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

router = APIRouter(tags=["my inflation (Part 2)"])


class PersonalInflationRequest(BaseModel):
    spending: dict[str, float]  # {"rent": 1200, "groceries": 300}, monthly dollars
    start_year: int = 2020
    end_year: int | None = None  # None = latest full year


class ProfileRequest(BaseModel):
    name: str
    spending: dict[str, float]


@router.post("/personal-inflation")
def personal_inflation(request: PersonalInflationRequest):
    # TODO (Part 2): add conn=Depends(get_db), then follow the docstring above.
    raise HTTPException(status_code=501, detail="Not built yet (Part 2)")


@router.post("/profiles", status_code=201)
def save_profile(request: ProfileRequest):
    # TODO (Part 2): add conn and cache dependencies, save, then invalidate.
    raise HTTPException(status_code=501, detail="Not built yet (Part 2)")


@router.get("/profiles")
def list_profiles():
    # TODO (Part 2): cached list of saved profiles.
    raise HTTPException(status_code=501, detail="Not built yet (Part 2)")
