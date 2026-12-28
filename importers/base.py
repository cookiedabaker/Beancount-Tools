import re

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

    UNKNOWN_ACCOUNT  = "Expenses:FIXME"
    TRANSFER_ACCOUNT = "Assets:ZeroSum:Transfers"

    def __init__(self, account_name: str, currency: str = "CAD", rules=()):
        """
        Args:
            account_name: Beancount account to post to
            currency: currency of the account
            rules: (regex, account) pairs that choose the other side of a
                transaction from its description; the first match wins
        """
        self.account_name = account_name
        self.currency = currency
        self.rules = [(re.compile(pattern), account) for pattern, account in rules]

    def counter_account(self, description: str) -> str:
        """Return the account for the other side of a transaction."""
        for pattern, account in self.rules:
            if pattern.search(description):
                return account
        return self.UNKNOWN_ACCOUNT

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