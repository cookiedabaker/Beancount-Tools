"""Check the importer's own entries, statement by statement and between them.
    python -m tests.audit_statements chequing path/to/statement.pdf [more.pdf ...]
"""
import sys

from beancount.core import data

from importers.td import TDSavingsImporter, TDChequingImporter
from settings import TD_ACCOUNTS

KINDS = {"savings": TDSavingsImporter, "chequing": TDChequingImporter}


def summarise(imp, path):
    """Return (opening date, opening, closing date, closing, transactions)."""
    entries = imp.extract(path, [])
    balances = [e for e in entries if isinstance(e, data.Balance)]
    txns = [(e.date, e.postings[0].units.number, e.narration)
            for e in entries if isinstance(e, data.Transaction)]
    if len(balances) < 2:
        return None
    first, last = balances[0], balances[-1]
    return first.date, first.amount.number, last.date, last.amount.number, txns


def audit(statements):
    """Yield a line for each problem found."""
    previous = None
    for start, opening, end, closing, txns in sorted(statements, key=lambda s: s[0]):
        inside = [t for t in txns if start <= t[0] < end]
        gap = opening + sum(t[1] for t in inside) - closing
        if gap:
            yield f"statement {start} to {end}: entries are off by {gap}"
        for t in txns:
            if t not in inside:
                yield f"statement {start} to {end}: dated outside it: {t[0]} {t[2][:12]!r}"
        if previous and previous[1] != opening:
            yield (f"between {previous[0]} and {start}: opening differs from "
                   f"last closing by {opening - previous[1]}")
        previous = (end, closing)


if __name__ == "__main__":
    kind, paths = sys.argv[1], sys.argv[2:]
    entry = TD_ACCOUNTS[kind]
    imp = KINDS[kind](entry["account"], entry["number"])
    statements = []
    for n, path in enumerate(paths, 1):
        result = summarise(imp, path)
        if result:
            statements.append(result)
        else:
            print(f"file {n}: fewer than two balances found")
    print(f"audited {len(statements)} of {len(paths)} files")
    for line in audit(statements):
        print(line)
