"""TD importers. TDImporterBase holds what every TD statement shares;
TDBankImporter holds the chequing/savings table format."""
import re
from datetime import datetime, date, timedelta
from typing import Optional

from beancount.core import data, amount, flags

from importers.base import BaseImporter
from pdf2csv import TableLayout, ColumnBoundary, BoundingBox, StatementPeriod
from pdf2csv import get_page_words, extract_statement_period, extract_transactions_from_pdf


OPENING_LABELS = ("BALANCE FORWARD", "STARTING BALANCE")
# e.g. "AB123 TFR-TO 1234567": a reference, a direction and the other account
TRANSFER_PATTERN = re.compile(r"^([A-Z0-9]{5}) TFR-(?:FR|TO) (\d{7}|C/C)$")

# Text that starts the fee summaries and notices printed below the table
END_MARKERS = ("Account/Transaction Type", "Overdraft Limit", "ACCOUNT ISSUED BY")

TD_BANK_LAYOUT_PRE2020 = TableLayout(
    columns = {
        "description": ColumnBoundary(min=0,     max=209),
        "withdrawal":  ColumnBoundary(min=209,   max=320),
        "deposit":     ColumnBoundary(min=320,   max=395),
        "date":        ColumnBoundary(min=395,   max=460),
        "balance":     ColumnBoundary(min=460),
    },
    y_min = 302,
    y_max = 750,
    end_markers = END_MARKERS,
    skip_descriptions = ("DESCRIPTION",),
    statement_period_bbox=BoundingBox(x0=430, y0=250, x1=535, y1=275),
)

TD_BANK_LAYOUT_POST2020 = TableLayout(
    columns = {
        "description": ColumnBoundary(min=0,     max=207),
        "withdrawal":  ColumnBoundary(min=207,   max=310),
        "deposit":     ColumnBoundary(min=310,   max=410),
        "date":        ColumnBoundary(min=410,   max=452),
        "balance":     ColumnBoundary(min=452),
    },
    y_min = 297,
    y_max = 750,
    end_markers = END_MARKERS,
    skip_descriptions = ("DESCRIPTION",),
    statement_period_bbox=BoundingBox(x0=412, y0=238, x1=548, y1=255),
    fragmented_text=True
)

# Older names, still used by the test scripts
TD_SAVINGS_LAYOUT_PRE2020 = TD_BANK_LAYOUT_PRE2020
TD_SAVINGS_LAYOUT_POST2020 = TD_BANK_LAYOUT_POST2020


class TDImporterBase(BaseImporter):
    """Shared by all TD statements. Makes no assumption about the table."""

    ACCEPTED_MIMETYPES = ("application/pdf",)
    # Header region holding the account number (excludes the transaction table)
    ACCOUNT_NUMBER_BBOX = BoundingBox(x0=125, y0=255, x1=230, y1=285)
    NAME = "td"

    def __init__(self, account_name: str, number: str = "", currency: str = "CAD"):
        """
        Args:
            account_name: Beancount account to post to
            number: account number used to recognise statements; if empty,
                identify() never matches
            currency: currency of the account
        """
        super().__init__(account_name, currency)
        self.number = re.sub(r"\D", "", number)
        self._cache = (None, None)

    def _get_page_words(self, filepath: str) -> list:
        """
        Return page words and cache them. Only read the file if the cache is
        empty or the filepath has changed.
        """
        if self._cache[0] != filepath:
            self._cache = (filepath, get_page_words(filepath))
        return self._cache[1]

    def _period(self, filepath: str) -> Optional[StatementPeriod]:
        """
        Return the statement period, or None if not found. Each statement
        family must override this, since headers differ.
        """
        raise NotImplementedError

    def identify(self, filepath: str) -> bool:
        """Return True if this PDF's header holds this account's number."""
        if not self.number or not self._check_mimetype(filepath):
            return False
        words = self._get_page_words(filepath)[0]
        region = sorted(
            (w for w in words if self.ACCOUNT_NUMBER_BBOX.contains(w[0], w[1])),
            key=lambda w: (round(w[1]), w[0]),
        )
        return self.number in re.sub(r"\D", "", "".join(w[4] for w in region))

    def filename(self, filepath: str) -> str:
        """Suggest a canonical filename for archiving."""
        return f"td_{self.NAME}.pdf"

    def deduplicate(self, entries, existing) -> None:
        """
        Do nothing. Statements don't overlap, so similar-looking transactions
        are real repeats and must not be commented out.
        """

    # Keep last: this method name hides datetime.date for anything below it
    def date(self, filepath: str):
        """Statement end date, used by beangulp when archiving."""
        period = self._period(filepath)
        if period is None:
            return None
        return date(period.end_year, period.end_month, period.end_day)


class TDBankImporter(TDImporterBase):
    """Chequing and savings statements."""

    NEW_FORMAT_DATE = date(2020, 11, 30)  # Date where the new format starts

    def __init__(self, account_name: str, number: str = "", currency: str = "CAD",
                 own_numbers=()):
        """
        Args:
            own_numbers: numbers of your own TD accounts; transfers naming one
                of them, or your TD credit card (C/C), go to the transfer account
        """
        super().__init__(account_name, number, currency)
        # Descriptions show only the last 7 digits of an account number
        tails = [re.sub(r"\D", "", n)[-7:] for n in own_numbers]
        others = "|".join([t for t in tails if t] + ["C/C"])
        self.rules = [(
            re.compile(rf"^[A-Z0-9]{{5}} TFR-(?:FR|TO) (?:{others})$"),
            self.TRANSFER_ACCOUNT,
        ), (
            # Card paid as a bill payment rather than a transfer
            re.compile(r"^TD VISA "),
            self.TRANSFER_ACCOUNT,
        )]

    def _links(self, description: str, txn_date: date) -> frozenset:
        """Link both sides of a transfer using TD's reference and the date."""
        match = TRANSFER_PATTERN.match(description)
        if not match:
            return data.EMPTY_SET
        return frozenset({f"td-{match[1]}-{txn_date:%Y%m%d}"})

    def _period(self, filepath: str) -> Optional[StatementPeriod]:
        """Try the pre-2020 header position, then the post-2020 one."""
        words = self._get_page_words(filepath)
        for layout in (TD_BANK_LAYOUT_PRE2020, TD_BANK_LAYOUT_POST2020):
            period = extract_statement_period(words, bbox=layout.statement_period_bbox)
            if period:
                return period
        return None

    def _parse_amount(self, raw: str):
        """TD marks overdrawn balances with a trailing OD: make them negative."""
        if raw.endswith("OD"):
            return -super()._parse_amount(raw[:-2])
        return super()._parse_amount(raw)

    def _get_layout(self, filepath: str) -> Optional[TableLayout]:
        """Choose the table layout from the statement's end month."""
        period = self._period(filepath)
        if period is None:
            return None
        if date(period.end_year, period.end_month, 1) >= self.NEW_FORMAT_DATE:
            return TD_BANK_LAYOUT_POST2020
        return TD_BANK_LAYOUT_PRE2020

    def extract(self, filepath: str, existing):
        """
        Extract entries from the PDF: one transaction per row, plus balance
        assertions for the opening and closing balances.
        """
        layout = self._get_layout(filepath)
        if layout is None:
            return []

        page_words = self._get_page_words(filepath)
        rows, period = extract_transactions_from_pdf(page_words, layout)

        if not period:
            raise ValueError(f"Could not determine statement period from {filepath}")

        entries = []
        closing = None

        for row in rows:
            date_raw    = row.get("date", "")
            description = row.get("description", "")
            with_raw    = row.get("withdrawal", "")
            dep_raw     = row.get("deposit", "")
            bal_raw     = row.get("balance", "")

            try:
                month = datetime.strptime(date_raw[:3], "%b").month
            except ValueError:
                continue
            
            year = period.resolve_year(month)
            txn_date = self._parse_date(date_raw, year)
            if not txn_date:
                continue

            if dep_raw:
                txn_amount = self._parse_amount(dep_raw)
            elif with_raw:
                txn_amount = -self._parse_amount(with_raw)
            else:
                # Balance assertion for BALANCE FORWARD row
                if bal_raw and description in OPENING_LABELS:
                    balance = self._parse_amount(bal_raw)
                    meta = data.new_metadata(filepath, 0)
                    entries.append(
                        data.Balance(
                            meta=meta,
                            date=txn_date + timedelta(days=1),
                            account=self.account_name,
                            amount=amount.Amount(balance, self.currency),
                            tolerance=None,
                            diff_amount=None,
                        )
                    )
                continue

            if bal_raw:
                closing = (txn_date, self._parse_amount(bal_raw))

            meta = data.new_metadata(filepath, 0)
            txn = data.Transaction(
                meta=meta,
                date=txn_date,
                flag=flags.FLAG_OKAY,
                payee=None,
                narration=description,
                tags=data.EMPTY_SET,
                links=self._links(description, txn_date),
                postings=[
                    data.Posting(
                        account=self.account_name,
                        units=amount.Amount(txn_amount, self.currency),
                        cost=None,
                        price=None,
                        flag=None,
                        meta=None,
                    ),
                    data.Posting(
                        account=self.counter_account(description),
                        units=amount.Amount(-txn_amount, self.currency),
                        cost=None,
                        price=None,
                        flag=None,
                        meta=None,
                    ),
                ],
            )
            entries.append(txn)

        if closing:
            last_date, balance = closing
            entries.append(
                data.Balance(
                    meta=data.new_metadata(filepath, 0),
                    date=last_date + timedelta(days=1),
                    account=self.account_name,
                    amount=amount.Amount(balance, self.currency),
                    tolerance=None,
                    diff_amount=None,
                )
            )

        return entries


class TDSavingsImporter(TDBankImporter):
    """Importer for TD savings PDF statements."""

    NAME = "savings"


class TDChequingImporter(TDBankImporter):
    """Importer for TD chequing PDF statements."""

    NAME = "chequing"
