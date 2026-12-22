import beangulp
from beangulp import mimetypes
from beancount.core import data, amount, flags
from beancount.core.number import D
from datetime import datetime, date, timedelta
from typing import Optional

from pdf2csv import TableLayout, ColumnBoundary, BoundingBox
from pdf2csv import get_page_words, extract_statement_period, extract_transactions_from_pdf


TD_SAVINGS_LAYOUT_PRE2020 = TableLayout(
    columns = {
        "description": ColumnBoundary(min=0,     max=209),
        "withdrawal":  ColumnBoundary(min=209,   max=320),
        "deposit":     ColumnBoundary(min=320,   max=395),
        "date":        ColumnBoundary(min=395,   max=460),
        "balance":     ColumnBoundary(min=460),
    },
    y_min = 302,
    y_max = 590,
    skip_descriptions = ("DESCRIPTION",),
    statement_period_bbox=BoundingBox(x0=430, y0=250, x1=535, y1=275),
    identifier_bbox=BoundingBox(x0=265, y0=260, x1=345, y1=280),
    identifier_text="EVRY DAY SAV",
)

TD_SAVINGS_LAYOUT_POST2020 = TableLayout(
    columns = {
        "description": ColumnBoundary(min=0,     max=207),
        "withdrawal":  ColumnBoundary(min=207,   max=310),
        "deposit":     ColumnBoundary(min=310,   max=410),
        "date":        ColumnBoundary(min=410,   max=452),
        "balance":     ColumnBoundary(min=452),
    },
    y_min = 297,
    y_max = 592,
    skip_descriptions = ("DESCRIPTION",),
    statement_period_bbox=BoundingBox(x0=412, y0=238, x1=548, y1=255),
    identifier_bbox=BoundingBox(x0=255, y0=240, x1=380, y1=275),
    identifier_text="EPREM SAV",
    fragmented_text=True
)

OPENING_LABELS = ("BALANCE FORWARD", "STARTING BALANCE")


class TDSavingsImporter(beangulp.Importer):
    """Importer for TD Savings PDF statements."""

    NEW_FORMAT_DATE = date(2020, 11, 30) # Date where new format of file starts

    def __init__(
        self, 
        account_name: str, 
        currency: str = "CAD"
    ):
        self.account_name = account_name
        self.currency = currency

    def _get_page_words(self, filepath: str) -> tuple:
        """
        Return page words and cache them. Only read file if cache does not
        exist or filepath has changed.
        """
        if not hasattr(self, '_page_words_cache') or self._page_words_cache[0] != filepath:
            self._page_words_cache = (filepath, get_page_words(filepath))
        return self._page_words_cache[1]

    def _has_identifier(self, words, layout) -> bool:
        region = sorted(
            (w for w in words if layout.identifier_bbox.contains(w[0], w[1])),
            key=lambda w: (round(w[1]), w[0]),
        )
        text = "".join(w[4] for w in region)
        return layout.identifier_text.replace(" ", "") in text

    
    def _get_layout(self, filepath: str) -> Optional[TableLayout]:
        """
        Determine the correct layout based on the identifier text and
        statement period found in the PDF.
        """
        page_words = self._get_page_words(filepath)

        # Check for old account name identifier
        if self._has_identifier(page_words[0], TD_SAVINGS_LAYOUT_PRE2020):
            return TD_SAVINGS_LAYOUT_PRE2020

        # Check for new account name identifier
        if self._has_identifier(page_words[0], TD_SAVINGS_LAYOUT_POST2020):
            # Try the pre-2020 period bbox first (transitional statement)
            period = extract_statement_period(
                page_words,
                bbox=TD_SAVINGS_LAYOUT_PRE2020.statement_period_bbox,
            )
            # If not found, try the post-2020 period bbox
            if period is None:
                period = extract_statement_period(
                    page_words,
                    bbox=TD_SAVINGS_LAYOUT_POST2020.statement_period_bbox,
                )
            if period is None:
                return None
            end_date = date(period.end_year, period.end_month, 1)
            if end_date >= self.NEW_FORMAT_DATE:
                return TD_SAVINGS_LAYOUT_POST2020
            else:
                return TD_SAVINGS_LAYOUT_PRE2020

        return None

    def _parse_amount(self, raw: str):
        """Convert a string like '4,250.18' to a Decimal."""
        return D(raw.replace(",", ""))
    
    def _parse_date(self, raw: str, year: int):
        """Convert 'JAN02' to a datetime.date."""
        try:
            return datetime.strptime(f"{raw}{year}", "%b%d%Y").date()
        except ValueError:
            return None

    def identify(self, filepath: str):
        """Return True if this looks like a TD savings statement."""

        print(f"Identify called with: {filepath}")

        mimetype, _ = mimetypes.guess_type(filepath)
        if mimetype != "application/pdf":
            print("rejected: mimetype")
            return False
        if not filepath.lower().endswith(".pdf"):
            print("rejected: extension")
            return False

        return self._get_layout(filepath) is not None

    def filename(self, filepath):
        """Suggest a canonical filename for archiving."""
        return "td_savings.pdf"

    def account(self, filepath):
        """Return the account associated with this importer."""
        return self.account_name
    
    def extract(self, filepath: str, existing):
        """Extract transactions from the PDF."""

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
            date = self._parse_date(date_raw, year)
            if not date:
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
                            date=date + timedelta(days=1),
                            account=self.account_name,
                            amount=amount.Amount(balance, self.currency),
                            tolerance=None,
                            diff_amount=None,
                        )
                    )
                continue

            if bal_raw:
                closing = (date, self._parse_amount(bal_raw))
            meta = data.new_metadata(filepath, 0)
            txn = data.Transaction(
                meta=meta,
                date=date,
                flag=flags.FLAG_OKAY,
                payee=None,
                narration=description,
                tags=data.EMPTY_SET,
                links=data.EMPTY_SET,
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
                        account="Expenses:FIXME",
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
            entries.append(data.Balance(
                meta=data.new_metadata(filepath, 0),
                date=last_date + timedelta(days=1),
                account=self.account_name,
                amount=amount.Amount(balance, self.currency),
                tolerance=None,
                diff_amount=None,
            ))

        return entries

    def date(self, filepath: str):
        """Statement end date, used by beangulp when archiving."""
        layout = self._get_layout(filepath)
        if layout is None:
            return None
        period = extract_statement_period(
            self._get_page_words(filepath), bbox=layout.statement_period_bbox
        )
        if period is None:
            return None
        return date(period.end_year, period.end_month, period.end_day)
