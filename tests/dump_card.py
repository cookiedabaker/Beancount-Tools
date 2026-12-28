"""Show word positions around a credit card table, with all digits masked.
    python -m tests.dump_card path/to/statement.pdf page_number

Skips everything above "STATEMENT" (card number) and from the payment slip
down (address).
"""
import re
import sys

from pdf2csv import get_page_words


def region(words):
    tops = [w[1] for w in words if w[4] in ("STATEMENT", "TRANSACTION")]
    if not tops:
        return []
    top = min(tops)
    slip = [w[1] for w in words if w[4] == "CANADA" and w[1] > top]
    bottom = min(slip) - 40 if slip else float("inf")
    return [w for w in words if top - 2 <= w[1] < bottom]


if __name__ == "__main__":
    page = get_page_words(sys.argv[1])[int(sys.argv[2]) - 1]
    found = region(page)
    for w in sorted(found, key=lambda w: (round(w[1]), w[0])):
        text = re.sub(r"\d", "9", w[4])
        print(f"x0={w[0]:6.1f} x1={w[2]:6.1f} y0={w[1]:6.1f}  {text!r}")
    if not found:
        print("No table heading found on this page.")
