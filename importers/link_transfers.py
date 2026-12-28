"""beangulp hook: give card payments the same link as the bank side.

Card payments carry no reference, so they are matched to a transfer by
opposite amount and nearest date, after all files have been extracted.
"""
from beancount.core import data

from importers.base import BaseImporter

WINDOW_DAYS = 5


def _amount(txn):
    """The amount posted to the transfer account, or None."""
    for p in txn.postings:
        if p.account == BaseImporter.TRANSFER_ACCOUNT:
            return p.units.number
    return None


def _day(txn):
    return txn.meta.get("transaction_date", txn.date)


def link_transfers(extracted, existing_entries):
    entries = [e for _, found, _, _ in extracted for e in found
               if isinstance(e, data.Transaction) and _amount(e) is not None]
    counts = {}
    for e in entries:
        for link in e.links:
            counts[link] = counts.get(link, 0) + 1

    # Anything not already sharing its link with a second entry
    single = [e for e in entries if all(counts[l] < 2 for l in e.links)]
    cards = [e for e in single if "transaction_date" in e.meta]
    banks = [e for e in single if "transaction_date" not in e.meta]

    # Closest dates first, so one payment can't take another's partner
    candidates = sorted(
        (abs((_day(card) - bank.date).days), i, j)
        for i, card in enumerate(cards)
        for j, bank in enumerate(banks)
        if _amount(card) == -_amount(bank)
    )
    links, used = {}, set()
    for gap, i, j in candidates:
        card, bank = cards[i], banks[j]
        if gap > WINDOW_DAYS or id(card) in links or id(bank) in used:
            continue
        link = next(iter(bank.links), None)
        if link is None:  # e.g. a bill payment, which has no reference
            link = f"td-pay-{bank.date:%Y%m%d}-{int(abs(_amount(bank)) * 100)}"
            links[id(bank)] = frozenset({link})
        links[id(card)] = frozenset({link})
        used.add(id(bank))

    return [
        (filename,
         [e._replace(links=links[id(e)]) if id(e) in links else e for e in found],
         account, importer)
        for filename, found, account, importer in extracted
    ]
