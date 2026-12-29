"""TD chequing/savings CSV exports.

Columns: Date, Transaction Description, Withdrawals, Deposits, Balance.
The files hold no account number, so the account comes from the filename.
"""
import csv
import os
from datetime import date, timedelta

from beancount.core import data, amount, flags
from beancount.core.number import D

from importers.td import TDBankImporter

HEADER = ["Date", "Transaction Description", "Withdrawals", "Deposits", "Balance"]


def money(raw: str):
    return D(raw.strip().replace(",", "") or "0")


def broken_row(rows: list):
    """Index of the first row whose balance doesn't follow on, or None."""
    for i in range(1, len(rows)):
        if rows[i - 1]["balance"] + rows[i]["amount"] != rows[i]["balance"]:
            return i
    return None


def read_csv(path: str) -> list:
    """Return rows oldest first. Raises ValueError if the balances don't chain."""
    with open(path, newline="", encoding="utf-8-sig") as f:
        lines = [line for line in csv.reader(f) if line]
    if not lines or lines[0] != HEADER:
        raise ValueError("unexpected header")

    rows = [
        {"line": n, "date": date.fromisoformat(day),
         "description": " ".join(desc.split()),
         "amount": money(deposit) - money(withdrawal),
         "balance": money(balance)}
        for n, (day, desc, withdrawal, deposit, balance) in enumerate(lines[1:], 2)
    ]
    if not rows:
        raise ValueError("no transactions")

    # Exports may list the newest row first
    if broken_row(rows) is not None and broken_row(rows[::-1]) is None:
        rows.reverse()
    bad = broken_row(rows)
    if bad is not None:
        raise ValueError(f"balance does not follow on at line {rows[bad]['line']}")
    if any(a["date"] > b["date"] for a, b in zip(rows, rows[1:])):
        raise ValueError("dates are out of order")
    return rows


class TDCsvImporter(TDBankImporter):
    """Importer for TD chequing and savings CSV exports."""

    def __init__(self, account_name: str, kind: str, name_part: str,
                 currency: str = "CAD", own_numbers=()):
        """
        Args:
            kind: "chequing" or "savings", used in the archive filename
            name_part: text that this account's CSV filenames contain
        """
        super().__init__(account_name, "", currency, own_numbers=own_numbers)
        self.NAME = kind
        self.name_part = name_part.lower()

    def identify(self, filepath: str) -> bool:
        name = os.path.basename(filepath).lower()
        if not (name.endswith(".csv") and self.name_part in name):
            return False
        with open(filepath, newline="", encoding="utf-8-sig", errors="replace") as f:
            return next(csv.reader(f), None) == HEADER

    def filename(self, filepath: str) -> str:
        return f"td_{self.NAME}.csv"

    def _balance(self, filepath, day, number):
        return data.Balance(data.new_metadata(filepath, 0), day, self.account_name,
                            amount.Amount(number, self.currency), None, None)

    def extract(self, filepath: str, existing):
        rows = read_csv(filepath)
        first, last = rows[0], rows[-1]
        entries = [self._balance(filepath, first["date"],
                                 first["balance"] - first["amount"])]
        for row in rows:
            postings = [
                data.Posting(self.account_name,
                             amount.Amount(row["amount"], self.currency),
                             None, None, None, None),
                data.Posting(self.counter_account(row["description"]),
                             amount.Amount(-row["amount"], self.currency),
                             None, None, None, None),
            ]
            entries.append(data.Transaction(
                data.new_metadata(filepath, row["line"]), row["date"],
                flags.FLAG_OKAY, None, row["description"], data.EMPTY_SET,
                self._links(row["description"], row["date"]), postings))
        entries.append(self._balance(
            filepath, last["date"] + timedelta(days=1), last["balance"]))
        return entries

    # Keep last: this method name hides datetime.date for anything below it
    def date(self, filepath: str):
        return read_csv(filepath)[-1]["date"]
