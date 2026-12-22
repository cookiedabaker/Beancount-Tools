"""Show the top of the page 1 table, with all digits masked.
    python -m tests.dump_table path/to/statement.pdf
"""
import re
import sys

from pdf2csv import get_page_words, extract_transactions_from_pdf
from importers.td import TD_SAVINGS_LAYOUT_POST2020 as layout


def mask(text):
    return re.sub(r"\d", "9", text)


pages = get_page_words(sys.argv[1])

print("raw words:")
for w in sorted(pages[0], key=lambda w: (round(w[1]), w[0])):
    if 287 <= w[1] <= 325:
        print(f"  x0={w[0]:6.1f} x1={w[2]:6.1f} y0={w[1]:6.1f}  {mask(w[4])!r}")

print("parsed rows:")
rows, _ = extract_transactions_from_pdf(pages, layout)
for row in rows[:3]:
    print("  ", {name: mask(value) for name, value in row.items()})
