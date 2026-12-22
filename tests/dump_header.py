"""Show how the header of page 1 is read, with long numbers masked.
    python -m tests.dump_header path/to/statement.pdf
"""
import re
import sys

from pdf2csv import get_page_words, join_fragments

words = [w for w in get_page_words(sys.argv[1])[0]
         if w[0] >= 250 and 220 <= w[1] <= 295]


def mask(text):
    return re.sub(r"\d{4,}", "####", text)


for w in sorted(words, key=lambda w: (round(w[1]), w[0])):
    print(f"x0={w[0]:6.1f} x1={w[2]:6.1f} y0={w[1]:6.1f}  {mask(w[4])!r}")

print("joined:", [mask(t) for y in sorted({round(w[1]) for w in words})
                  for t in join_fragments([w for w in words if round(w[1]) == y])])
