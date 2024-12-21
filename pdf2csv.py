#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# Created on: 2024-12-12

"""
psd2csv.py converts bank statements in PDF format to a usable csv format for
    further use in beancount imports.
"""

import pymupdf
import pandas as pd

dir_path = "S:\\Finance\\TD\\Extra Monies\\"
statement_filename = "EXTRA_MONIES_8080-6490810_Apr_28-May_31_2023.pdf"
statement_path = dir_path + statement_filename

bbox = [20, 280, 580, 612] # top to bottom
table_x_bounds = [60, 204, 312, 408, 450, 548] # left to right
# table_y_bounds = [297, 307, 317, 326, 336, 593]

def get_resolution(page_size: list, page, check=True):
    cropbox = {}
    cropbox['x'] = page.cropbox[2] / page_size[0]
    cropbox['y'] = page.cropbox[3] / page_size[1]

    if check == True and cropbox['x'] != cropbox['y']:
        raise ValueError
    
    return cropbox


def get_table(
        statement_path: str, 
        bbox: tuple[int, int, int ,int], 
        table_col_bounds: tuple[int, ...]) -> pd.DataFrame:
    with pymupdf.open(statement_path) as doc:
        for page in doc:
            words = page.get_text("words", sort=True, clip=bbox)
            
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
                    x_bound[1] = last_word[2] # assigned right-most x_bound
                    while x_bound[1] > table_col_bounds[col_counter]:
                        row.append("")
                        col_counter += 1
                    # output += str(x_bound)
                    row.append(output)
                    x_bound[0] = word[0] # assign left-most x-bound
                    table.append(row)
                    
                    # reset variables
                    col_counter = 1
                    row = []
                    output = ""

                if abs(last_word[2] - word[0]) <= _word_threshold or output == "":
                    output += word[4]
                elif abs(last_word[2] - word[0]) <= _space_threshold:
                    output += " " + word[4]
                else:
                    x_bound[1] = last_word[2] # assigned right-most x_bound
                    while x_bound[1] > table_col_bounds[col_counter]:
                        row.append("")
                        col_counter += 1
                    # output += str(x_bound)
                    row.append(output)
                    col_counter += 1
                    x_bound[0] = word[0] # assign left-most x-bound
                    output = word[4]

                last_word = word

            x_bound[1] = word[2]
            # output += str(x_bound)
            row.append(output)

            table.append(row)

            # print(words)
            # print(table)
    return(pd.DataFrame(table[1:], columns=table[0])) 

print(get_table(statement_path, bbox, table_x_bounds))

    #    table = page.find_tables(clip=bbox, strategy='lines')
        # print(table[0].to_pandas())
