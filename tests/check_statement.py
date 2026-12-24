"""Reconcile real statements locally. Run from the repo root:
    python -m tests.check_statement path/to/statement.pdf [more.pdf ...]
"""
import sys
from decimal import Decimal

from importers.td import TDSavingsImporter, OPENING_LABELS
from pdf2csv import extract_transactions_from_pdf


def num(imp, raw):
    return imp._parse_amount(raw) if raw else Decimal(0)


def check(path):
    imp = TDSavingsImporter("Assets:TD:Savings")
    layout = imp._get_layout(path)
    if layout is None:
        return "FAIL: layout not recognised"
    rows, period = extract_transactions_from_pdf(imp._get_page_words(path), layout)
    if period is None:
        return "FAIL: no statement period"
    running, count, checked, unverified = None, 0, 0, 0
    for i, row in enumerate(rows):
        dep, wd, bal = (num(imp, row.get(k)) for k in ("deposit", "withdrawal", "balance"))
        if running is None:
            if row.get("description") not in OPENING_LABELS:
                return "FAIL: first row is not BALANCE FORWARD"
            running = bal
            continue
        running += dep - wd
        count += bool(dep or wd)
        unverified += bool(dep or wd)
        if row.get("balance"):
            if running != bal:
                return f"FAIL: row {i} is off by {bal - running}"
            checked += 1
            unverified = 0
    if not checked:
        return "FAIL: nothing to reconcile against"
    if unverified:
        return f"FAIL: {unverified} rows after the last printed balance"
    return f"OK: {count} transactions, {checked} balances matched"


if __name__ == "__main__":
    for path in sys.argv[1:]:
        try:
            print(path, "->", check(path))
        except Exception as e:
            print(path, "-> ERROR:", type(e).__name__, e)
