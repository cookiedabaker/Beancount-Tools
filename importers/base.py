import beangulp
from beangulp import mimetypes
from beancount.core.number import D
from datetime import datetime, date
from typing import Optional

class BaseImporter(beangulp.Importer):
    """
    Top-level base class for all importers.
    Provides universal helpers shared across all institutions and file types.
    """

    ACCEPTED_MIMETYPES = ()  # subclasses override this

    def __init__(self, account_name: str, currency: str = "CAD"):
        self.account_name = account_name
        self.currency = currency

    def account(self, filepath: str) -> str:
        return self.account_name

    def _check_mimetype(self, filepath: str) -> bool:
        """Return True if the file type is accepted by this importer."""
        mimetype, _ = mimetypes.guess_type(filepath)
        return mimetype in self.ACCEPTED_MIMETYPES
    
    def _parse_amount(self, raw: str) -> Optional[D]:
        """Convert a string like '4,250.18' to a Decimal."""
        return D(raw.replace(",", ""))
    
    def _parse_date(self, raw: str, year: int) -> Optional[date]:
        """Convert 'JAN02' to a datetime.date."""
        try:
            return datetime.strptime(f"{raw}{year}", "%b%d%Y").date()
        except ValueError:
            return None