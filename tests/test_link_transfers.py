from collections import namedtuple
from datetime import date

from beancount.core import data

from importers.link_transfers import link_transfers

Units = namedtuple("Units", "number")


def txn(day, number, links=(), meta=None):
    posting = data.Posting("Assets:ZeroSum:Transfers", Units(number), None, None, None, None)
    return data.Transaction(meta or {}, day, "*", None, "x", data.EMPTY_SET,
                            frozenset(links), [posting])


def test_card_payments_take_the_bank_link():
    bank = [txn(date(2023, 3, 15), 2000, ["td-A"]), txn(date(2023, 9, 1), 893)]
    card = [txn(date(2023, 3, 16), -2000, meta={"transaction_date": date(2023, 3, 15)}),
            txn(date(2023, 9, 5), -893, meta={"transaction_date": date(2023, 9, 1)})]
    (_, b, _, _), (_, c, _, _) = link_transfers(
        [("b", bank, "B", None), ("c", card, "C", None)], [])
    assert c[0].links == b[0].links == {"td-A"}
    assert c[1].links == b[1].links and len(c[1].links) == 1
