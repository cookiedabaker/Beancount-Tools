"""Reconcile credit card statements.
    python -m tests.check_card path/to/statement.pdf [more.pdf ...]
"""
import sys

from importers.td_card import read_statement
from pdf2csv import get_page_words

if __name__ == "__main__":
    for n, path in enumerate(sys.argv[1:], 1):
        try:
            s = read_statement(get_page_words(path))
            print(f"file {n}: OK {s['end']}: {len(s['rows'])} transactions")
        except Exception as e:
            print(f"file {n}: FAIL {type(e).__name__}: {e}")
