"""Report transfers in a ledger that don't pair up.
    python -m tests.check_transfers ledger.beancount
"""
import re
import sys
from collections import defaultdict

from beancount import loader
from beancount.core import data

from importers.base import BaseImporter


def mask(text):
    return re.sub(r"\d{4,}", "####", text)


if __name__ == "__main__":
    links, unrouted = defaultdict(list), []
    for e in loader.load_file(sys.argv[1])[0]:
        if not isinstance(e, data.Transaction):
            continue
        accounts = {p.account: p.units.number for p in e.postings}
        if BaseImporter.TRANSFER_ACCOUNT in accounts:
            for link in e.links or {"(no link)"}:
                links[link].append((e, accounts[BaseImporter.TRANSFER_ACCOUNT]))
        elif "TFR-" in (e.narration or ""):
            unrouted.append(e)

    paired = 0
    for link, sides in sorted(links.items()):
        if len(sides) == 2 and sum(amount for _, amount in sides) == 0:
            paired += 1
        else:
            for e, _ in sides:
                print("unpaired:", e.date, mask(e.narration))
    for e in unrouted:
        print("not treated as a transfer:", e.date, mask(e.narration))
    print(f"{paired} pairs matched")
