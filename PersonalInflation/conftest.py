"""Lets pytest import `api` and `inflation` when run from the PersonalInflation/ folder."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
