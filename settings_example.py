# Copy to settings.py (which Git ignores) and fill in your own values.

### ACCOUNTS ###
TD_ACCOUNTS = {
    "chequing": {"number": "0000-0000000", "account": "Assets:TD:Chequing"},
    "savings":  {"number": "0000-0000000", "account": "Assets:TD:Savings"},
}

# Last four digits only
TD_CARD = {"last4": "0000", "account": "Liabilities:TD:CreditCard"}

# Text that each account's CSV filenames contain
TD_CSV = {"chequing": "chequing", "savings": "savings"}
