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

def get_resolution(page_size: list, page: pymupdf.Document, check=True):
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
                    while x_bound[1] > table_col_bounds[col_counter]:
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
                elif word[2] < table_col_bounds[col_counter]:
                    output += " " + word[4]
                else:
                    x_bound[1] = last_word[2] # assigned right-most x_bound

                    if col_counter == 1 and x_bound[0] > table_col_bounds[col_counter]:
                        _end_flag = True

                    while x_bound[1] > table_col_bounds[col_counter]:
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
    return(table[1:-1]) 

if __name__ == "__main__":
    from settings import STATEMENT_PATH, STATEMENT_FOLDER

    bbox = {}
    ### TD Savings Account ###
    table_x_bounds = [60, 204, 312, 408, 450, 548] # left to right
    # After 2022
    bbox["TD Savings >2020"] = [40, 280, 580, 612] # top to bottom
    # before 2022
    bbox["TD Savings <2020"] = [40, 300, 580, 612] # top to bottom

    # ### TD Checking Account ###
    # bbox = [20, 280, 580, 612]
    # # bbox = [20, 280, 580, 500] # top to bottom
    # table_x_bounds = [60, 204, 312, 408, 450, 548] # left to right

    # print(get_table(STATEMENT_PATH, bbox["TD Savings <2022"], table_x_bounds))

    df_list = []
    for statement in os.listdir(STATEMENT_FOLDER):
        print(STATEMENT_FOLDER + statement)

        statement_date = strptime(os.path.splitext(statement)[0][-11:], "%b_%d_%Y")
        print(statement_date.tm_mon)

        if statement_date.tm_year <= 2020 or (statement_date.tm_year == 2020 and statement_date.tm_mon >= 12):
            statement_bbox = bbox["TD Savings <2020"]
        else:
            statement_bbox = bbox["TD Savings >2020"]
        
        df = get_table(STATEMENT_FOLDER + statement, statement_bbox, table_x_bounds)
        # print(df[:-1])
        for row in df:
            df_list.append(row)
        
    print(df_list)
    final_df = pd.DataFrame(df_list, columns=["Description", "Withdrawals", "Deposits", "Date", "Balance"])
    print(final_df)
