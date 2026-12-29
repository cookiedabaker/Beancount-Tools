"""Check TD CSV exports.
    python -m tests.check_csv path/to/export.csv [more.csv ...]
"""
import sys

from importers.td_csv import read_csv

if __name__ == "__main__":
    for n, path in enumerate(sys.argv[1:], 1):
        try:
            rows = read_csv(path)
            print(f"file {n}: OK {rows[0]['date']} to {rows[-1]['date']}, "
                  f"{len(rows)} rows")
        except Exception as e:
            print(f"file {n}: FAIL {type(e).__name__}: {e}")
