#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# Created on: 2024-12-12

"""
psd2csv.py converts bank statements in PDF format to a usable csv table 
    format for further use in beancount imports.
"""

import pymupdf
import csv
import re
from dataclasses import dataclass
from typing import Optional


### Table Layout ###

@dataclass
class BoundingBox:
    """A rectangular region of a PDF page defined by its coordinates
    (x0, y0, x1, y1)."""
    x0: float
    y0: float
    x1: float
    y1: float

    def contains(self, x: float, y: float) -> bool:
        """Tests if a given x and y value is contained within the 
        defined bounding box."""
        return self.x0 <= x <= self.x1 and self.y0 <= y <= self.y1

@dataclass
class ColumnBoundary:
    """
    Defines the x-range for a single column.
    
    Args:
        min: x0 (left side) of the column
        max: [optional] x1 (right side) of the column
    """
    min: float = 0.0
    max: float = float("inf")

    def contains(self, x: float) -> bool:
        """Tests if a given x value falls within the column boundaries."""
        return self.min <= x < self.max

@dataclass
class TableLayout:
    """
    Describes the spatial layout of a pdf's transaction table.

    Args:
        columns: dict mapping column name -> ColumnBoundary
        y_min: y0 (top) of the table header row (transactions start)
        y_max: y0 (bottom) where table content ends (footer starts)
        y_tolerance: how many points of y-variation still counts as the same row;
            default is 3.0
        skip_descriptions: row descriptions to exclude from output entirely
        statement_period_bbox: bounding box encompassing the statement period
        identifier_bbox: bounding box encompassing the document indentifier
        identifier_text: text to test identification against
        fragmented_text: boolean for if text is returned fragmented from pymupdf
    """
    columns: dict[str, ColumnBoundary]
    y_min: float
    y_max: float
    y_tolerance: float = 3.0
    skip_descriptions: tuple[str, ...] = ("DESCRIPTION",)
    statement_period_bbox: Optional[BoundingBox] = None  # if None, scan full page
    identifier_bbox: Optional[BoundingBox] = None
    identifier_text: Optional[str] = None
    fragmented_text: bool = False

    def classify_column(self, x: float) -> str:
        """Return the column name for a given x coordinate, or 'unknown'."""
        for name, boundary in self.columns.items():
            if boundary.contains(x):
                return name
        return "unknown"


### Data Classes ###

@dataclass
class WordToken:
    """
    Data construct to contain a word and their bounding box extracted 
    from the PDF.
    """
    x0: float
    y0: float
    x1: float
    y1: float
    text: str
    layout: TableLayout

    @property
    def col(self) -> str:
        """Compares the x0 position of the word to the layout table columns."""
        return self.layout.classify_column(self.x0)

@dataclass
class StatementPeriod:
    """
    Represents the date range of a statement.
    Handles statements that span two calendar years (e.g. DEC-JAN).
    """
    start_month: int
    start_year: int
    end_month: int
    end_year: int

    def resolve_year(self, month: int) -> int:
        """
        Given a transaction month, return the correct year.

        If the statement spans two years, months from the start month
        onward belong to start_year, and months up to the end month
        belong to end_year.
        """
        if self.start_year == self.end_year:
            return self.start_year

        # Statement spans two years (e.g. DEC/17 -> JAN/18)
        # Months >= start_month are in the earlier year,
        # months <= end_month are in the later year
        if month >= self.start_month:
            return self.start_year
        else:
            return self.end_year

MONTH_ABBR = {
    "JAN": 1, "FEB": 2,  "MAR": 3,  "APR": 4,
    "MAY": 5, "JUN": 6,  "JUL": 7,  "AUG": 8,
    "SEP": 9, "OCT": 10, "NOV": 11, "DEC": 12,
}


### Helpers ###

def get_page_words(pdf_path: str) -> list[list[tuple]]:
    """
    Open a PDF and return raw word tuples grouped by page.
    Each word tuple is (x0, y0, x1, y1, text, block, line, word).
    """
    with pymupdf.open(pdf_path) as doc:
        return [page.get_text("words") for page in doc]

def join_fragments(
    words: list[tuple],
    gap_threshold: float = 3.0,
) -> list[str]:
    """
    Rejoin character fragments into whole words based on horizontal proximity.
    Fragments within gap_threshold of each other are considered the same token.

    Args:
        words: list of raw word tuples (x0, y0, x1, y1, text, ...)
        gap_threshold: maximum horizontal gap between fragments of the same word
    Returns:
        list of reassembled token strings
    """
    if not words:
        return []

    sorted_words = sorted(words, key=lambda w: w[0])
    tokens = []
    current_token = sorted_words[0][4]
    current_x1 = sorted_words[0][2]

    for w in sorted_words[1:]:
        x0, _, x1, _, text, *_ = w
        if x0 - current_x1 <= gap_threshold:
            current_token += text
        else:
            tokens.append(current_token)
            current_token = text
        current_x1 = x1

    tokens.append(current_token)
    return tokens

def group_into_rows(
    words: list[WordToken],
    y_tolerance: float
) -> list[list[WordToken]]:
    """
    Groups words from a PDF imported word list into the rows within a specific
    tolerance.
    """
    if not words:
        return []

    sorted_words = sorted(words, key=lambda w: (round(w.y0 / y_tolerance), w.x0))
    rows = []
    current_row = [sorted_words[0]]
    current_y = sorted_words[0].y0

    for word in sorted_words[1:]:
        if abs(word.y0 - current_y) <= y_tolerance:
            current_row.append(word)
        else:
            rows.append(current_row)
            current_row = [word]
            current_y = word.y0

    rows.append(current_row)
    return rows


### PDF Parser ###

def extract_statement_period(
    page_words: list[list[tuple]],
    bbox: Optional[BoundingBox] = None,
) -> Optional[StatementPeriod]:
    """
    Scan the extracted words for a date range of the form 'DEC 29/17 - JAN 31/18'.
    If bbox is provided, only words within that region are considered.
    Falls back to full-page scanning if bbox is None.
    
    Returns None if no date range is found.
    """
    for words_on_page in page_words:
        # Filter to bounding box if provided
        if bbox is not None:
            region_words = [
                w for w in words_on_page
                if bbox.contains(w[0], w[1])
            ]
            words = join_fragments(region_words)
        else:
            words = [w[4] for w in words_on_page]

        for i, word in enumerate(words):
            # Look for a month token followed by DD/YY
            if word in MONTH_ABBR and i + 1 < len(words):
                next_word = words[i + 1]
                if re.match(r"\d{2}/\d{2}", next_word):
                    month      = MONTH_ABBR[word]
                    year_short = next_word.split("/")[1]
                    year       = int("20" + year_short)

                    # Check if there's a second date range after a '-'
                    if (i + 4 < len(words)
                            and words[i + 2] == "-"
                            and words[i + 3] in MONTH_ABBR
                            and re.match(r"\d{2}/\d{2}", words[i + 4])):

                        end_month      = MONTH_ABBR[words[i + 3]]
                        end_year_short = words[i + 4].split("/")[1]
                        end_year       = int("20" + end_year_short)

                        return StatementPeriod(
                            start_month = month,
                            start_year = year,
                            end_month = end_month,
                            end_year = end_year,
                        )

    return None

def extract_transactions_from_pdf(
    page_words: list[list[tuple]],
    layout: TableLayout,
    date_col: str = "date",
    desc_col: str = "description"
) -> tuple[list[dict], Optional[StatementPeriod]]:
    """
    Extract transactions from a PDF statement using the provided layout.
    Also returns a StatementPeriod for year resolution during import.

    Args:
        page_words : list tuple structure containing words from a pdf, by page
        layout : TableLayout describing column boundaries and y-range
        date_col : name of the column containing dates
        desc_col : name of the column containing descriptions
    Returns:
        rows : list of dicts with raw string values per column
        period : StatementPeriod parsed from the statement header, or None
    """
    
    # page_words = get_page_words(pdf_path)

    period = extract_statement_period(
        page_words,
        bbox=layout.statement_period_bbox,
    )
    
    all_rows = []
    for words_on_page in page_words:
            # Collect words from a single page at a time, filtered to table y-range
        page_tokens = []
        for w in words_on_page:
            x0, y0, x1, y1, text, *_ = w
            if layout.y_min <= y0 <= layout.y_max:
                page_tokens.append(WordToken(x0, y0, x1, y1, text, layout))

            # Group into rows per-page so y-coords don't bleed across pages
        all_rows.extend(group_into_rows(page_tokens, layout.y_tolerance))

    rows_out = []
    for row in all_rows:
        bucketed = {}
        for col_name in layout.columns:
            words_in_col = [w.text for w in row if w.col == col_name]

            if layout.fragmented_text:
                # Convert WordTokens back to tuples for join_fragments
                raw_tuples = [(w.x0, w.y0, w.x1, w.y1, w.text) for w in words_in_col]
                bucketed[col_name] = " ".join(join_fragments(raw_tuples))
            else:
                bucketed[col_name] = " ".join(w.text for w in words_in_col).strip()

        description = bucketed.get(desc_col, "")
        date_raw    = bucketed.get(date_col, "")

        if not date_raw or description in layout.skip_descriptions:
            continue

        rows_out.append(bucketed)

    return rows_out, period


### CSV Export ###

def transactions_to_csv(rows: list[dict], output_path: str):
    """Writes a list of rows, as organized by group_into_rows() to csv."""
    if not rows:
        print("No rows found.")
        return
    with open(output_path, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)
    print(f"Wrote {len(rows)} transactions to {output_path}")

def extract_words_to_csv(
    words: list[list[tuple]],
    output_csv: str = "words.csv",
):
    """
    Extract all words from a PDF with their coordinates.
    Columns: page, x0, y0, x1, y1, word
    """
    rows = []

    for page_num, page in enumerate(words):
        for word in page:
            x0, y0, x1, y1, text, block_no, line_no, word_no = word
            rows.append({
                "page": page_num + 1,
                "x0": round(x0, 2),
                "y0": round(y0, 2),
                "x1": round(x1, 2),
                "y1": round(y1, 2),
                "text": text,
                "block": block_no,
                "line": line_no,
            })

    with open(output_csv, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=["page","x0","y0","x1","y1","text","block","line"])
        writer.writeheader()
        writer.writerows(rows)

    print(f"Wrote {len(rows)} words to {output_csv}")


### Standalone Diagnostics ###

if __name__ == "__main__":
    from settings import STATEMENT_PATH, STATEMENT_NAME
    pdf = file_input = STATEMENT_PATH + STATEMENT_NAME

    extract_words_to_csv(get_page_words(pdf))
    # exit()

    import sys
    from importers.td import TD_SAVINGS_LAYOUT_PRE2020
    pdf    = sys.argv[1] if len(sys.argv) > 1 else pdf
    out    = sys.argv[2] if len(sys.argv) > 2 else "transactions.csv"
    rows, period = extract_transactions_from_pdf(get_page_words(pdf), TD_SAVINGS_LAYOUT_PRE2020)
    if period:
        print(f"Statement period: {period.start_month}/{period.start_year}"
              f" - {period.end_month}/{period.end_year}")
    else:
        print("Warning: could not determine statement period.")
    transactions_to_csv(rows, out)