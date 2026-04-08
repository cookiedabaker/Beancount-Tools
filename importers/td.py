import beangulp
from beangulp import mimetypes
from beancount.core import data, amount, flags
from beancount.core.number import D
from datetime import datetime
from pdf2csv import (TableLayout, ColumnBoundary, BoundingBox, 
    get_page_words, extract_transactions_from_pdf)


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
)


class TDSavingsImporter(beangulp.Importer):
    """Importer for TD Savings PDF statements."""

    def __init__(
        self, 
        account_name: str, 
        table_layout: TableLayout = TD_SAVINGS_LAYOUT_PRE2020, 
        currency: str = "CAD"
    ):
        self.account_name = account_name
        self.currency = currency
        self.layout = table_layout

    def _get_page_words(self, filepath: str) -> tuple:
        """
        Return page words and cache them. Only read file if cache does not
        exist or filepath has changed.
        """
        if not hasattr(self, '_page_words_cache') or self._page_words_cache[0] != filepath:
            self._page_words_cache = (filepath, get_page_words(filepath))
        return self._page_words_cache[1]
    
    def _parse_amount(self, raw: str):
        """Convert a string like '4,250.18' to a Decimal."""
        return D(raw.replace(",", ""))
    
    def _parse_date(self, raw: str, year: int):
        """Convert 'JAN02' to a datetime.date."""
        try:
            return datetime.strptime(f"{raw}{year}", "%b%d%Y").date()
        except ValueError:
            return None

    def identify(self, filepath):
        """Return True if this looks like a TD savings statement."""

        print(f"Identify called with: {filepath}")

        if not self.layout.identifier_bbox or not self.layout.identifier_text:
            return False

        mimetype, encoding = mimetypes.guess_type(filepath)
        if mimetype == "application/pdf":
            if not filepath.lower().endswith(".pdf"):
                print("rejected: extension")
                return False
            try:
                page_words = self._get_page_words(filepath)
                region_text = " ".join(
                    w[4] for w in page_words[0]
                    if self.layout.identifier_bbox.contains(w[0], w[1])
                )
                return self.layout.identifier_text in region_text
            except Exception:
                return False
            
        elif mimetype == "text/csv":
            if not filepath.lower().endswith(".csv"):
                return False
            return False
        
        else:
            print("rejected: mimetype")
            return False

    def filename(self, filepath):
        """Suggest a canonical filename for archiving."""
        return "td_savings.pdf"

    def account(self, filepath):
        """Return the account associated with this importer."""
        return self.account_name
    
    def extract(self, filepath, existing):
        """Extract transactions from the PDF."""

        page_words = self._get_page_words(filepath)
        rows, period = extract_transactions_from_pdf(page_words, self.layout)

        if not period:
            raise ValueError(f"Could not determine statement period from {filepath}")

        entries = []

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
                if bal_raw and description == "BALANCE FORWARD":
                    balance = self._parse_amount(bal_raw)
                    meta = data.new_metadata(filepath, 0)
                    entries.append(
                        data.Balance(
                            meta=meta,
                            date=date,
                            account=self.account_name,
                            amount=amount.Amount(balance, self.currency),
                            tolerance=None,
                            diff_amount=None,
                        )
                    )
                continue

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

        return entries

