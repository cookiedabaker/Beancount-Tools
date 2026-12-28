"""Report transfers in a ledger that don't pair up.
    python -m tests.check_transfers ledger.beancount

Pairs on the shared link first, then on opposite amounts a few days apart
(card payments carry no reference).
"""
import re
import sys
from collections import defaultdict

from beancount import loader
from beancount.core import data

from importers.base import BaseImporter

WINDOW_DAYS = 5


def mask(text):
    return re.sub(r"\d{4,}", "####", text)


def pair(sides):
    """sides: (date, amount, narration, links). Return (link, amount, unpaired)."""
    links = defaultdict(list)
    for side in sides:
        for link in side[3]:
            links[link].append(side)
    used, by_link = set(), 0
    for group in links.values():
        if len(group) == 2 and group[0][1] + group[1][1] == 0:
            by_link += 1
            used.update(id(side) for side in group)
    left = sorted((s for s in sides if id(s) not in used), key=lambda s: s[0])
    by_amount, unpaired = 0, []
    while left:
        first = left.pop(0)
        matches = [s for s in left if s[1] == -first[1]
                   and (s[0] - first[0]).days <= WINDOW_DAYS]
        if matches:
            left.remove(matches[0])
            by_amount += 1
        else:
            unpaired.append(first)
    return by_link, by_amount, unpaired


if __name__ == "__main__":
    sides, unrouted = [], []
    for e in loader.load_file(sys.argv[1])[0]:
        if not isinstance(e, data.Transaction):
            continue
        accounts = {p.account: p.units.number for p in e.postings}
        if BaseImporter.TRANSFER_ACCOUNT in accounts:
            sides.append((e.date, accounts[BaseImporter.TRANSFER_ACCOUNT],
                          e.narration, e.links or set()))
        elif re.search(r"TFR-|PAYMENT - THANK|TD VISA", e.narration or ""):
            unrouted.append(e)

    by_link, by_amount, unpaired = pair(sides)
    for day, _, narration, _ in unpaired:
        print("unpaired:", day, mask(narration))
    for e in unrouted:
        print("not treated as a transfer:", e.date, mask(e.narration))
    print(f"{by_link} pairs matched by link, {by_amount} by amount and date")
