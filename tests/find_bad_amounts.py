"""Show table cells that should be amounts but aren't, with digits masked.
    python -m tests.find_bad_amounts path/to/statement.pdf [more.pdf ...]
"""
import re
import sys
from decimal import Decimal, InvalidOperation

from importers.td import TDSavingsImporter
from pdf2csv import extract_transactions_from_pdf


def is_amount(raw):
    try:
        Decimal(raw.replace(",", ""))
        return True
    except InvalidOperation:
        return False


def mask(value):
    return re.sub(r"\d", "9", value)


if __name__ == "__main__":
    imp = TDSavingsImporter("Assets:TD:Check")
    for n, path in enumerate(sys.argv[1:], 1):
        layout = imp._get_layout(path)
        if layout is None:
            continue
        pages = imp._get_page_words(path)
        for page_no, page in enumerate(pages, 1):
            rows, _ = extract_transactions_from_pdf([page], layout)
            for row_no, row in enumerate(rows, 1):
                bad = [k for k in ("withdrawal", "deposit", "balance")
                       if row.get(k) and not is_amount(row[k])]
                if bad:
                    print(f"file {n}, page {page_no} of {len(pages)}, row {row_no} of {len(rows)}:",
                          {k: mask(v) for k, v in row.items() if v})
