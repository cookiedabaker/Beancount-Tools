import csv
from dateutil import parser
from datetime import timedelta

def format_date(date: str, 
                year: int = None,
                month: int = None,
                day: int = None,
                day_delta: int = None):
    """Reformats any date to YYYY-MM-DD format and allows for overriding some or
    all date parameters, including shifting the date by a given amount."""

    date_obj = parser.parse(date)
    
    if day_delta is not None:
        date_obj = date_obj + timedelta(days=day_delta)

    if year is not None:
        date_obj = date_obj.replace(year=year)
    if month is not None:
        date_obj = date_obj.replace(month=month)
    if day is not None:
        date_obj = date_obj.replace(day=day)

    return date_obj.strftime('%Y-%m-%d')

def get_table(input_file: str, 
              row: int=None, 
              split_header=False, 
              csv_delim=',') -> list:
    
    with open(input_file) as f:
        reader = csv.reader(f, delimiter=csv_delim)
     
        if split_header:
            header = next(reader)
    
        csv_list = list(reader)

    table_list = []
    if row is not None:
        if split_header:
            header = header[row]

        for r in csv_list:
            item = r[row]
            if item not in table_list:
                table_list.append(item)
    else:
        table_list = csv_list

    if split_header:
        return(header, table_list)
    else:
        return(table_list)
    
if __name__ == '__main__':
    print(format_date('NOV20', year=2018, day_delta=-1))