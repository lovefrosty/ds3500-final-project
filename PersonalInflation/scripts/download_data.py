"""Download every series in config.yaml from FRED into data/raw/.

Run once from the PersonalInflation/ folder (needs internet):

    python scripts/download_data.py

Then commit data/raw/*.csv. The files are small, and committing them means
everyone on the team works with exactly the same data.

If a download fails, open https://fred.stlouisfed.org/series/<FRED_ID>,
click Download -> CSV, and save the file as data/raw/<FRED_ID>.csv.
"""
import sys

import _path  # noqa: F401  (must come before importing inflation)
import requests

from inflation.config import RAW_DATA_DIR, load_config

FRED_CSV_URL = "https://fred.stlouisfed.org/graph/fredgraph.csv?id={fred_id}"


def download_one(fred_id):
    """Download one series. Returns True if it worked."""
    url = FRED_CSV_URL.format(fred_id=fred_id)
    try:
        response = requests.get(url, timeout=30, headers={"User-Agent": "DS3500 student project"})
        response.raise_for_status()  # turns 404, 500, ... into an error
    except requests.exceptions.RequestException as error:
        print(f"  FAILED {fred_id}: {error}")
        return False

    # A real FRED CSV starts with a header like "observation_date,CPIAUCNS".
    # Anything else (like an HTML error page) means the ID is wrong.
    first_line = response.text.splitlines()[0] if response.text else ""
    if "date" not in first_line.lower():
        print(f"  FAILED {fred_id}: the response is not a FRED CSV (check the series ID)")
        return False

    out_path = RAW_DATA_DIR / f"{fred_id}.csv"
    out_path.write_text(response.text, encoding="utf-8")
    rows = len(response.text.splitlines()) - 1
    print(f"  saved {out_path.name} ({rows} rows)")
    return True


def main():
    RAW_DATA_DIR.mkdir(parents=True, exist_ok=True)
    config = load_config()

    failed = []
    for series in config["series"]:
        print(f"Downloading {series['name']} ({series['fred_id']})")
        if not download_one(series["fred_id"]):
            failed.append(series["fred_id"])

    if failed:
        print(f"\nDone, but these failed: {failed}")
        sys.exit(1)
    print("\nDone. Next: python scripts/load_data.py")


if __name__ == "__main__":
    main()
