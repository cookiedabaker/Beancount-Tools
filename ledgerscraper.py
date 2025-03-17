import os
from miscutils import format_date

def format_account_list(
        posting_date, 
        directive: str, 
        account_type: str, 
        account_list: list):
    
    formatted_list = ''

    account_formatting = '{} {} {}:{}'
    # final_formatting = '{:<48} {}'
    for account in account_list:
        formatted_list += account_formatting.format(posting_date, directive, account_type, account) + "\n"

    return(formatted_list)

def format_price_list(
        price_list: list, 
        currency: str, 
        base_currency: str, 
        rows: tuple=(0, 1),
        rounding: int=None):
    
    """Returns a
    """
    
    formatted_list = ''

    price_formatting = '{} price {} {} {}\n'

    if rounding:
        rounding_str = '{:.' + str(rounding) + 'f}'

    for price_entry in price_list:
        date = format_date(price_entry[rows[0]])
        if rounding:
            price = rounding_str.format(float(price_entry[rows[1]].replace(',','')))
        else:
            price = price_entry[rows[1]]
        formatted_list += price_formatting.format(date, currency, price, base_currency)

    return(formatted_list)

def format_postings(posting_list: list, metadata: dict):
    formatted_postings = ''

    from_formatting = 4*' ' + '{:<43}-{} DOGE '
    to_formatting = 4*' ' + '{:<44}{} DOGE '

    for item in posting_list:
        posting_date = item[metadata['date']]
        payee = item[metadata['note']]
        txn_id = item[metadata['id']]
        address = item[metadata['address']]
        amount = item[metadata['amount']]
        from_account = metadata['from account']
        to_account = metadata['to account']
        exchange_rate = item[metadata['exchange rate']]

        formatted_postings += format_date(posting_date) + ' * "' + payee + '"\n'
        formatted_postings += 4*' ' + 'id: "' + txn_id + '"\n'
        formatted_postings += 4*' ' + 'address: "' + address + '"\n'
        # formatted_postings += 4*' ' + from_account + '\n'
        # formatted_postings += from_formatting.format(from_account, 1000*float(amount)) + '@ ' + '{:.4f}'.format(1000*float(exchange_rate)) + ' CAD\n'
        # formatted_postings += to_formatting.format(to_account, 1000*float(amount)) + '{' + '{:.4f}'.format(1000*float(exchange_rate)) + ' CAD}\n\n'
        formatted_postings += from_formatting.format(from_account, float(amount))+ '\n'
        formatted_postings += to_formatting.format(to_account, float(amount)) + '\n\n'

    return(formatted_postings)

def write_file(filename: str, string: str):
    """Takes a formatted string and saves it to a text file."""
    # Need to implement check on if there is an extension and make sure that there isn't any.
    with open(filename + ".txt", 'w') as f:
        f.write(string)

if __name__ == '__main__':
    
    ### Getting all Expense accounts from Mint
    # from settings import MINT_FILE
    # posting_date = '1997-01-30'
    # _, category_list = get_table(MINT_FILE, 5, True)
    # # print(category_list)
    # print(format_account_list(posting_date, category_list, 'Expenses'))

    ### Adding Conversions to Doge File
    # import csv
    # from settings import DOGE_FILE, CMC_FILE, USD_FILE
    # from miscutils import format_date, get_table

    # doge_headers, doge_list = get_table(DOGE_FILE, split_header=True)
    # _, cmc_list = get_table(CMC_FILE, split_header=True, csv_delim=';')
    # _, usd_list = get_table(USD_FILE, split_header=True)

    # doge_headers.append("DOGE-USD")
    # doge_headers.append("USD-CAD")

    # final_list = []
    # final_list.append(doge_headers)

    # for i in range(len(doge_list)):
    #     date = format_date(doge_list[i][1])

    #     for j in cmc_list:
    #         if date == format_date(j[11]):
    #             doge_list[i].append(j[8])

    #     row_length = len(doge_list[i])
    #     for j in usd_list:
    #         if date == format_date(j[0]):
    #             doge_list[i].append(j[1])
    #     if len(doge_list[i]) == row_length:
    #         for j in usd_list:
    #             if format_date(date, day_delta=-1) == format_date(j[0]):
    #                 doge_list[i].append(j[1])
    #     if len(doge_list[i]) == row_length:
    #         for j in usd_list:
    #             if format_date(date, day_delta=-2) == format_date(j[0]):
    #                 doge_list[i].append(j[1])

    #     final_list.append(doge_list[i])

    # with open('Formatted DOGE Transactions.csv', 'w', newline='') as f:
    #     writer = csv.writer(f)
    #     writer.writerows(final_list)

    from settings import FINAL_DOGE_FILE
    from miscutils import get_table

    # metadata = {
    #     'date': 1,
    #     'note': 3,
    #     'amount': 5,
    #     'id': 6,
    #     'address': 4,
    #     'exchange rate': 9,
    #     'from account': "Income:Crypto:DogeHouse",
    #     'to account': "Assets:Crypto:Wallet"
    # }

    # _, doge_list = get_table(FINAL_DOGE_FILE, split_header=True)
    
    # format_postings(doge_list, metadata)

    from settings import DOGE_CAD_FILE

    _, doge_list = get_table(DOGE_CAD_FILE, split_header=True)
    
    format_price_list(doge_list, "DOGE", "CAD", "DOGE Price.txt", rows=(0,1))
