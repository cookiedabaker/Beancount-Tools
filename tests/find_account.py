"""Report where an account number appears in a PDF, without printing it.
    python -m tests.find_account path/to/statement.pdf
"""
import re
import sys
from getpass import getpass

from pdf2csv import get_page_words


def find(pages, number):
    target = re.sub(r"\D", "", number)
    for page_no, words in enumerate(pages, 1):
        lines = {}
        for w in words:
            lines.setdefault(round(w[1]), []).append(w)
        for _, line in sorted(lines.items()):
            digits, owners = "", []
            for w in sorted(line, key=lambda w: w[0]):
                found = re.sub(r"\D", "", w[4])
                digits += found
                owners += [w] * len(found)
            start = digits.find(target) if target else -1
            if start >= 0:
                hit = owners[start:start + len(target)]
                yield (page_no, hit[0][0], hit[-1][2], hit[0][1], len(set(hit)))


if __name__ == "__main__":
    number = getpass("Account number (hidden): ")
    hits = list(find(get_page_words(sys.argv[1]), number))
    for page_no, x0, x1, y0, pieces in hits:
        print(f"page {page_no}: x0={x0:.1f} x1={x1:.1f} y0={y0:.1f} pieces={pieces}")
    if not hits:
        print("Not found. Try without the branch digits.")
