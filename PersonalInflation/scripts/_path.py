"""Lets the scripts in this folder import the `inflation` package.

Python only looks for packages in the folder the script is in (scripts/).
This adds the PersonalInflation/ folder too. Every script imports this first.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
