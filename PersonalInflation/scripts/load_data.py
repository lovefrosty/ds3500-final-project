"""Clean every raw FRED file and load it into SQLite (data/inflation.db).

Run from the PersonalInflation/ folder:

    python scripts/load_data.py

Safe to run again: each series' old prices are replaced, not duplicated.
"""
import sys

import _path  # noqa: F401  (must come before importing inflation)

from inflation.config import RAW_DATA_DIR, get_db_path, load_config
from inflation.db import get_connection
from inflation.pipeline import run_pipeline
from inflation.storage import PriceStorage


def main():
    config = load_config()
    conn = get_connection()
    storage = PriceStorage(conn)

    missing_files = []
    print(f"Loading into {get_db_path()}\n")
    print(f"{'series':<18}{'loaded':>8}{'not num':>9}{'dupes':>7}{'missing':>9}"
          f"{'old':>6}{'outliers':>10}{'final':>7}")

    for series in config["series"]:
        path = RAW_DATA_DIR / f"{series['fred_id']}.csv"
        if not path.exists():
            missing_files.append(path.name)
            continue

        df, report = run_pipeline(path, config)
        storage.save_series(
            series["key"], series["fred_id"], series["name"], series["kind"], series["region"]
        )
        storage.save_prices(series["key"], df)

        print(f"{series['key']:<18}{report['rows_loaded']:>8}{report['not_numbers']:>9}"
              f"{report['duplicates_removed']:>7}{report['missing_removed']:>9}"
              f"{report['old_rows_removed']:>6}{report['outliers_removed']:>10}{report['rows_final']:>7}")

    conn.close()

    if missing_files:
        print(f"\nThese raw files are missing: {missing_files}")
        print("Run: python scripts/download_data.py")
        sys.exit(1)
    print("\nDone. Start the API with: uvicorn api.main:app --reload")


if __name__ == "__main__":
    main()
