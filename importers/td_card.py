"""TD credit card statements.

A transaction is a line with a transaction date, a posting date and an amount.
Lines just below it with only description text (wrapped names, foreign currency
details) belong to it.
"""
import re
from datetime import date, datetime, timedelta

from beancount.core import data, amount, flags
from beancount.core.number import D

from importers.td import TDImporterBase
from pdf2csv import StatementPeriod

# Left edges (x0) of the columns. Anything from TABLE_RIGHT on is the sidebar.
POSTING_LEFT, DESCRIPTION_LEFT, AMOUNT_LEFT, TABLE_RIGHT = 90, 135, 285, 355
TABLE_LEFT = 30   # left of this is a print code in the margin of even pages
WRAP_GAP = 12  # wrapped lines are 10pt apart, separate transactions about 19pt

AMOUNT_RE = re.compile(r"^-?\$[\d,]+\.\d{2}$")
DATE_RE = re.compile(r"^[A-Z]{3} \d{1,2}$")
PERIOD_RE = re.compile(r"(\w+) (\d{1,2}), (\d{4}) to (\w+) (\d{1,2}), (\d{4})")
FOREIGN_RE = re.compile(
    r" ?FOREIGN CURRENCY ([\d,.]+) ([A-Z]{3}) @ ?EXCHANGE RATE ([\d.]+)")


def money(raw: str):
    """Convert '-$1,234.56' to a Decimal."""
    return D(raw.replace("$", "").replace(",", ""))


def lines(words: list, tolerance: float = 3.0) -> list:
    """Group words into lines, top to bottom, each sorted left to right."""
    grouped = []
    words = [w for w in words if w[0] >= TABLE_LEFT]
    for word in sorted(words, key=lambda w: (w[1], w[0])):
        if grouped and word[1] - grouped[-1][0][1] <= tolerance:
            grouped[-1].append(word)
        else:
            grouped.append([word])
    return [sorted(line, key=lambda w: w[0]) for line in grouped]


def text(line: list, left: float = 0, right: float = TABLE_RIGHT) -> str:
    return " ".join(w[4] for w in line if left <= w[0] < right)


def read_period(page: list):
    """Return (start, end) dates from the STATEMENT PERIOD line, or None."""
    for line in lines(page):
        match = PERIOD_RE.search(text(line))
        if "PERIOD:" in text(line) and match:
            m1, d1, y1, m2, d2, y2 = match.groups()
            return tuple(
                datetime.strptime(f"{m} {d} {y}", "%B %d %Y").date()
                for m, d, y in ((m1, d1, y1), (m2, d2, y2))
            )
    return None


def latest_date(raw: str, limit: date) -> date:
    """The latest 'SEP 14' that is not after limit (handles Dec/Jan)."""
    for year in (limit.year, limit.year - 1):
        try:
            found = datetime.strptime(f"{raw} {year}", "%b %d %Y").date()
        except ValueError:  # FEB 29 outside a leap year
            continue
        if found <= limit:
            return found
    raise ValueError(f"cannot place date {raw!r}")


def read_transactions(pages: list) -> list:
    rows = []
    for page in pages:
        current, last_y = None, 0
        for line in lines(page):
            trans = text(line, 0, POSTING_LEFT)
            posted = text(line, POSTING_LEFT, DESCRIPTION_LEFT)
            desc = text(line, DESCRIPTION_LEFT, AMOUNT_LEFT)
            value = text(line, AMOUNT_LEFT)
            y = line[0][1]
            if DATE_RE.match(trans) and DATE_RE.match(posted):
                if not AMOUNT_RE.match(value):
                    raise ValueError(f"no readable amount for {desc!r}")
                current = {"trans": trans, "posted": posted,
                           "description": desc, "amount": money(value)}
                rows.append(current)
                last_y = y
            elif current and desc and not (trans or posted or value):
                # Sidebar text can sit between lines, so only table text counts
                if y - last_y <= WRAP_GAP:
                    current["description"] += " " + desc
                    last_y = y
                else:
                    current = None
    return rows


def read_balances(page: list):
    """Return (previous balance, new balance) from page 1."""
    previous = new = None
    for line in lines(page):
        if "PREVIOUS STATEMENT BALANCE" in text(line):
            previous = money(text(line, AMOUNT_LEFT))
    # "NEW BALANCE" in the sidebar box; its amount sits slightly higher
    for word in page:
        if word[4] == "NEW" and 355 <= word[0] < 370:
            for other in page:
                if (other[0] > 480 and abs(other[1] - word[1]) <= 5
                        and AMOUNT_RE.match(other[4])):
                    new = money(other[4])
    return previous, new


def read_statement(pages: list) -> dict:
    """Parse and reconcile a whole statement. Raises ValueError if it can't."""
    period = read_period(pages[0])
    previous, new = read_balances(pages[0])
    if period is None or previous is None or new is None:
        raise ValueError("missing statement period or balances")
    start, end = period

    rows = read_transactions(pages)
    difference = previous + sum(r["amount"] for r in rows) - new
    if difference:
        raise ValueError(f"does not reconcile, off by {difference}")

    for row in rows:
        row["posting_date"] = latest_date(row.pop("posted"), end)
        row["transaction_date"] = latest_date(row.pop("trans"), row["posting_date"])
        match = FOREIGN_RE.search(row["description"])
        if match:
            row["foreign_amount"] = f"{match[1]} {match[2]}"
            row["exchange_rate"] = D(match[3])
            row["description"] = FOREIGN_RE.sub("", row["description"])
        # Some lines start with a blank token, which would break the rules
        row["description"] = " ".join(row["description"].split())
    return {"start": start, "end": end, "previous": previous,
            "new": new, "rows": rows}


class TDCreditCardImporter(TDImporterBase):
    """Importer for TD credit card PDF statements."""

    NAME = "credit_card"

    def __init__(self, account_name: str, last4: str = "", currency: str = "CAD"):
        super().__init__(account_name, last4, currency)
        self.rules = [(re.compile(r"^PAYMENT - THANK YOU"), self.TRANSFER_ACCOUNT)]

    def identify(self, filepath: str) -> bool:
        """A card statement whose header ends with this card's last four digits."""
        if not self.number or not self._check_mimetype(filepath):
            return False
        page = self._get_page_words(filepath)[0]
        if read_period(page) is None:
            return False
        top = min(w[1] for w in page if w[4] == "PERIOD:")
        return any(
            re.sub(r"\D", "", text(line)).endswith(self.number)
            for line in lines([w for w in page if w[1] < top])
        )

    def _period(self, filepath: str):
        found = read_period(self._get_page_words(filepath)[0])
        if found is None:
            return None
        start, end = found
        return StatementPeriod(start_month=start.month, start_year=start.year,
                               end_month=end.month, end_year=end.year,
                               end_day=end.day)

    def _posting(self, account, number):
        return data.Posting(account, amount.Amount(number, self.currency),
                            None, None, None, None)

    def _balance(self, filepath, day, owed):
        # A balance owing is negative on a liability account
        return data.Balance(data.new_metadata(filepath, 0), day, self.account_name,
                            amount.Amount(-owed, self.currency), None, None)

    def extract(self, filepath: str, existing):
        statement = read_statement(self._get_page_words(filepath))
        entries = [self._balance(filepath, statement["start"], statement["previous"])]
        for row in statement["rows"]:
            meta = data.new_metadata(filepath, 0)
            for key in ("transaction_date", "foreign_amount", "exchange_rate"):
                if key in row:
                    meta[key] = row[key]
            entries.append(data.Transaction(
                meta, row["posting_date"], flags.FLAG_OKAY, None,
                row["description"], data.EMPTY_SET, data.EMPTY_SET,
                [self._posting(self.account_name, -row["amount"]),
                 self._posting(self.counter_account(row["description"]),
                               row["amount"])],
            ))
        entries.append(self._balance(
            filepath, statement["end"] + timedelta(days=1), statement["new"]))
        return entries
