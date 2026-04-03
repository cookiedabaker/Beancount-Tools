#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# Created on: 2024-12-12

"""
psd2csv.py converts bank statements in PDF format to a usable csv format for
    further use in beancount imports.
"""

import pymupdf
import os
import pandas as pd
from time import strptime
import csv

_BBOX = {}
_TABLE_X_BOUNDS = {}
### TD Savings Account ###
_TABLE_X_BOUNDS["TD"] = [60, 204, 312, 408, 450, 548] # left to right
# After 2022
_BBOX["TD Savings >2020"] = [40, 280, 580, 612] # top to bottom
# before 2022
_BBOX["TD Savings <2020"] = [40, 300, 580, 612] # top to bottom

class StatementPDF():
    def __init__(self, statement_path):
        self.doc = pymupdf.open(statement_path)

def get_resolution(
        page_size: list, 
        page: pymupdf.Document, 
        check=True) -> dict:
    
    """Gets the cropbox resolution of a page from a PDF.
    
    Arguements:
        page_size: the physical dimensions of the page. [x dimension, y dimension]
        page: the page to get values from.
        check: whether to check if the resolution is the same in x and y.
    Returns:
        cropbox: the resolution in x and y of the page.
    """
    
    cropbox = {}
    cropbox['x'] = page.cropbox[2] / page_size[0]
    cropbox['y'] = page.cropbox[3] / page_size[1]

    if check == True and cropbox['x'] != cropbox['y']:
        raise ValueError
    
    return cropbox

def get_table(
        statement_path: str, 
        bbox: tuple[int, int, int ,int], 
        col_bounds: tuple[int, ...],
        include_headers=False,
        include_last_row=True) -> list:
    
    """Returns a table in list format from a bank statement in PDF format where 
    each list element is a table row representing one transaction.
    
    Arguments:
        statement_path: the filepath of the statement file.
        bbox: the bounding box of the table to be extracted. Order of tuple is
            top left to bottom right.
        col_bounds: the boundaries of the individual columns of the table.
        include_headers: whether to include the first line (usually headers) of
            the table.
        include_last_row: whether to include the last row of the table.
    Returns:
        table: a list of lists
    """
    
    _end_flag = False

    with pymupdf.open(statement_path) as doc:
        for page in doc:
            if _end_flag == True:
                break

            words = page.get_text("words", sort=True, clip=bbox)
            # print(words)

            cropbox = get_resolution([8.5,11], page)
            
            last_word = words[0]
            output = last_word[4]
            table = []
            row = []
            x_bound = [last_word[0], 0]
            
            _word_threshold = 2 # x threshold for joining words with no space
            _space_threshold = 4 # x threshold for joining words with a space
            col_counter = 1

            for word in words[1:]:
                line = last_word[1] # get the y location of the last word

                if line != word[1]:
                    if _end_flag == True:
                        break

                    x_bound[1] = last_word[2] # assigned right-most x_bound
                    while x_bound[1] > col_bounds[col_counter]:
                        row.append("")
                        col_counter += 1
                    # output += str(x_bound)
                    if col_counter == 4:
                        output += " " + os.path.splitext(statement_path)[0][-4:]
                    row.append(output)
                    x_bound[0] = word[0] # assign left-most x-bound
                    table.append(row)

                    # reset variables
                    col_counter = 1
                    row = []
                    output = ""

                if abs(last_word[2] - word[0]) <= _word_threshold or output == "":                    
                    output += word[4]
                # elif abs(last_word[2] - word[0]) <= _space_threshold:
                elif word[2] < col_bounds[col_counter]:
                    output += " " + word[4]
                else:
                    x_bound[1] = last_word[2] # assigned right-most x_bound

                    if col_counter == 1 and x_bound[0] > col_bounds[col_counter]:
                        _end_flag = True

                    while x_bound[1] > col_bounds[col_counter]:
                        row.append("")
                        col_counter += 1
                    # output += str(x_bound)
                    if col_counter == 4:
                        output += " " + os.path.splitext(statement_path)[0][-4:]
                    row.append(output)
                    col_counter += 1
                    x_bound[0] = word[0] # assign left-most x-bound
                    output = word[4]

                last_word = word

            x_bound[1] = word[2]
            # output += str(x_bound)
            row.append(output)

            table.append(row)

            # print(table)

        # table = page.find_tables(clip=bbox, strategy='lines')
        # print(table[0].to_pandas())
    if include_headers:
        if include_last_row:
            return(table)
        else:
            return(table[:-1])
    else:
        if include_last_row:
            return(table[1:])
        else:
            return(table[1:-1])

def make_dataframe(table: list, list_type='full') -> pd.DataFrame:
    if list_type.lower() == 'full':
        return pd.DataFrame(table, columns=["Description", "Withdrawals", "Deposits", "Date", "Balance"])


def _extract_words(input_file):
    with pymupdf.open(input_file) as doc:
        for i, page in enumerate(doc):
            print(f"\n--- Page {i+1} ---")
            print(page.get_text())

def _extract_words_to_csv(pdf_path, output_csv):
    """
    Extract all words from a PDF with their coordinates.
    Columns: page, x0, y0, x1, y1, word
    """
    rows = []

    with pymupdf.open(pdf_path) as doc:
        for page_num, page in enumerate(doc):
            words = page.get_text("words")
            # Each word: (x0, y0, x1, y1, text, block_no, line_no, word_no)
            for word in words:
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


if __name__ == "__main__":
    from settings import STATEMENT_PATH, STATEMENT_NAME

    file_input = STATEMENT_PATH + STATEMENT_NAME

    _extract_words_to_csv(file_input, "words.csv")

    

    # ### TD Checking Account ###
    # bbox = [20, 280, 580, 612]
    # # bbox = [20, 280, 580, 500] # top to bottom
    # table_x_bounds = [60, 204, 312, 408, 450, 548] # left to right

    # print(make_dataframe(get_table(STATEMENT_PATH, bbox["TD Savings <2020"], table_x_bounds)))

    # df_list = []
    # for statement in os.listdir(STATEMENT_FOLDER):
    #     print(STATEMENT_FOLDER + statement)

    #     statement_date = strptime(os.path.splitext(statement)[0][-11:], "%b_%d_%Y")
    #     print(statement_date.tm_mon)

    #     if statement_date.tm_year <= 2020 or (statement_date.tm_year == 2020 and statement_date.tm_mon >= 12):
    #         statement_bbox = bbox["TD Savings <2020"]
    #     else:
    #         statement_bbox = bbox["TD Savings >2020"]
        
    #     df = get_table(STATEMENT_FOLDER + statement, statement_bbox, table_x_bounds)
    #     # print(df[:-1])
    #     for row in df:
    #         df_list.append(row)
