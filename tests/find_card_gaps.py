"""List table lines that look like money or dates but weren't counted.
    python -m tests.find_card_gaps path/to/statement.pdf [more.pdf ...]
Prints only files that don't reconcile. All digits are masked.
"""
import re
import sys

from importers.td_card import (AMOUNT_LEFT, AMOUNT_RE, DATE_RE,
                               DESCRIPTION_LEFT, POSTING_LEFT, TABLE_RIGHT,
                               lines, read_statement, text)
from pdf2csv import get_page_words

MONTH = re.compile(r"^(JAN|FEB|MAR|APR|MAY|JUN|JUL|AUG|SEP|OCT|NOV|DEC)")


def suspects(page):
    for line in lines(page):
        table = [w for w in line if w[0] < TABLE_RIGHT]
        counted = (DATE_RE.match(text(line, 0, POSTING_LEFT))
                   and DATE_RE.match(text(line, POSTING_LEFT, DESCRIPTION_LEFT))
                   and AMOUNT_RE.match(text(line, AMOUNT_LEFT)))
        if table and not counted and any(
                "$" in w[4] or MONTH.match(w[4]) and w[0] < DESCRIPTION_LEFT
                for w in table):
            yield table


if __name__ == "__main__":
    for n, path in enumerate(sys.argv[1:], 1):
        pages = get_page_words(path)
        try:
            read_statement(pages)
            continue
        except ValueError as e:
            print(f"file {n}: {e}")
        for page_no, page in enumerate(pages, 1):
            for line in suspects(page):
                shown = " | ".join(f"{w[0]:.0f}:{re.sub(chr(92) + 'd', '9', w[4])}"
                                   for w in line)
                print(f"  page {page_no} y={line[0][1]:.0f}  {shown}")
