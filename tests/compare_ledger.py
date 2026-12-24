"""Show entries that differ between a ledger and a fresh import.
    python -m tests.compare_ledger ledger.beancount chequing statement.pdf [more.pdf ...]
"""
import sys
from collections import Counter

from beancount import loader
from beancount.core import data

from settings import TD_ACCOUNTS
from tests.audit_statements import KINDS


def amounts(entries, account):
    return Counter(
        (e.date, p.units.number)
        for e in entries if isinstance(e, data.Transaction)
        for p in e.postings if p.account == account and p.units is not None
    )


if __name__ == "__main__":
    ledger, kind, paths = sys.argv[1], sys.argv[2], sys.argv[3:]
    entry = TD_ACCOUNTS[kind]
    imp = KINDS[kind](entry["account"], entry["number"])
    fresh = Counter()
    for path in paths:
        fresh += amounts(imp.extract(path, []), entry["account"])
    booked = amounts(loader.load_file(ledger)[0], entry["account"])
    for day, value in sorted((booked - fresh).elements()):
        print("only in ledger:", day, value)
    for day, value in sorted((fresh - booked).elements()):
        print("missing from ledger:", day, value)
    print("compared", sum(booked.values()), "ledger and", sum(fresh.values()), "imported")
