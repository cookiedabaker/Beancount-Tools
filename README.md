# Beancount-Tools

Imports bank statements (PDF and CSV) into [Beancount](https://github.com/beancount/beancount) for viewing in [Fava](https://github.com/beancount/fava).

## What works

| Source | Format | Importer | Tested on |
|---|---|---|---|
| TD chequing and savings | PDF | `importers/td.py` | 2018–2024, both layouts (changed late 2020) |
| TD chequing and savings | CSV | `importers/td_csv.py` | 2025 to February 2026 |
| TD credit card | PDF | `importers/td_card.py` | 2018–2025 |

Transfers between these accounts are routed to `Assets:ZeroSum:Transfers` and both sides share a link.

Not built yet: CIBC, CapitalOne, Tangerine, RBC, Raymond James, Wealthsimple, Newton, crypto, pay statements, expense categories, cash back tracking.

## Setup

Developed with Python 3.12 on Windows.

```bash
python -m venv venv

# Windows (PowerShell)
venv\Scripts\Activate.ps1
# Windows (Command Prompt)
venv\Scripts\activate.bat
# macOS / Linux
source venv/bin/activate

pip install -r requirements.txt
pip install pytest
```

### 1. Settings

Copy `settings_example.py` to `settings.py` and fill it in. Git ignores `settings.py`; keep real numbers only there.

| Setting | Contents |
|---|---|
| `TD_ACCOUNTS` | For `savings` and `chequing`: the account number as `0000-0000000` and the Beancount account name |
| `TD_CARD` | Last four digits of the card and its Beancount account name |
| `TD_CSV` | For each account, text that its CSV filenames contain (CSV files hold no account number) |

`import.py` expects all three.

### 2. Statements

Put PDF and CSV files in `imports/` (ignored by Git). Downloaded filenames may contain account numbers, so take care when sharing output or screenshots.

CSV files need this header, including any you edit or create:

```
Date,Transaction Description,Withdrawals,Deposits,Balance
```

Dates are `YYYY-MM-DD`. CSV date ranges must not overlap PDF statements.

### 3. Ledger

Keep hand-written entries in your own `main.beancount` and `include` the generated file, so re-importing never overwrites your work.

```beancount
option "operating_currency" "CAD"

2017-01-01 open Assets:TD:Savings
2017-01-01 open Assets:TD:Chequing
2017-01-01 open Liabilities:TD:CreditCard
2017-01-01 open Assets:ZeroSum:Transfers
2017-01-01 open Expenses:FIXME
2017-01-01 open Equity:Opening-Balances

; supplies the balance that existed before your first statement
2017-01-01 pad Assets:TD:Savings      Equity:Opening-Balances
2017-01-01 pad Assets:TD:Chequing     Equity:Opening-Balances
2017-01-01 pad Liabilities:TD:CreditCard Equity:Opening-Balances

include "import.beancount"
```

Use the same account names as in `settings.py`. Remove any `pad` that `bean-check` reports as unused.

## Everyday commands

Run from the repository root.

```bash
python import.py identify imports                      # which importer takes which file
python import.py extract imports -o import.beancount   # import everything
bean-check main.beancount                              # verify balances
fava main.beancount                                    # browse
```

Files that no importer recognises are skipped, so compare the number imported with the number of files. A wrong account number in `settings.py` is the usual cause.

## Checks

Run these when statements are added or parsing code changes. File patterns are yours to fill in; in PowerShell, expand them as shown.

```powershell
python -m pytest tests
python -m tests.check_statement (Get-ChildItem imports\<bank-pattern>*.pdf).FullName
python -m tests.check_card (Get-ChildItem imports\<card-pattern>*.pdf).FullName
python -m tests.check_csv (Get-ChildItem imports\*.csv).FullName
python -m tests.check_transfers main.beancount
```

On macOS or Linux, pass the pattern directly: `python -m tests.check_card imports/<card-pattern>*.pdf`.

Before changing parsing code, save the current output. Compare after:

```bash
git diff --no-index baseline.beancount import.beancount
```

### Automated tests (`pytest`, made-up data)

| File | Covers |
|---|---|
| `test_td_savings.py` | Bank PDF parsing, balances, overdraft, footers, own-account transfers |
| `test_td_card.py` | Card parsing, wrapped and foreign currency lines, margin codes |
| `test_td_csv.py` | CSV row order and missing rows |
| `test_link_transfers.py` | Linking card payments to bank entries |

### Checks on real files

| Script | Use |
|---|---|
| `check_statement.py` | Reconciles TD chequing and savings PDFs |
| `check_card.py` | Reconciles TD card PDFs |
| `check_csv.py` | Verifies CSV running balances |
| `check_transfers.py` | Lists transfers with no partner |

### Troubleshooting

| Script | Use | Arguments |
|---|---|---|
| `audit_statements.py` | Balance gaps within and between bank PDFs | `savings\|chequing files…` |
| `compare_ledger.py` | Entries in a ledger that differ from a fresh import (bank PDFs) | `ledger savings\|chequing files…` |
| `find_bad_amounts.py` | Bank PDF cells that should be amounts but aren't | `files…` |
| `find_card_gaps.py` | Card lines that may have been missed | `files…` |
| `dump_header.py` | Word positions in a bank PDF header | `file` |
| `dump_table.py` | Word positions at the top of a bank PDF table | `file` |
| `dump_card.py` | Word positions on a card page | `file page` |
| `find_account.py` | Position of an account number (prompted, not printed) | `file` |

Dump scripts mask some or all digits, **not names or addresses**. Read the output before sharing it.

## How it fits together

| File | Purpose |
|---|---|
| `import.py` | Entry point: builds the importers from settings |
| `importers/base.py` | Shared amount and date parsing, rules for the other side of a transaction |
| `importers/td.py` | `TDImporterBase` (all TD PDFs), `TDBankImporter` (table layouts), savings and chequing |
| `importers/td_card.py` | TD credit card |
| `importers/td_csv.py` | TD CSV, reusing the bank transfer rules |
| `importers/link_transfers.py` | Runs after extraction: links card payments to the bank side |
| `pdf2csv.py` | PDF word extraction, table layouts, statement periods |
| `pdfutils.py` | Draws word boxes or a coordinate grid on a PDF, for measuring layouts |
| `ledgerscraper.py`, `miscutils.py` | Older standalone conversion helpers, not used by the importers |

`pdfutils.py` and running `pdf2csv.py` directly also need `STATEMENT_PATH` and `STATEMENT_NAME` in `settings.py`.

## Design choices and limits

- **Parsing is by position on the page.** A redesigned statement will need new coordinates.
- **Every statement should reconcile.** Parsing errors are meant to fail loudly, not skip rows.
- **Duplicate detection is off** for TD, because real repeat purchases were being commented out. Don't keep two copies of a statement in `imports/`.
- **Card entries use the posting date.** The purchase date is in `transaction_date` metadata.
- **Card payments carry no reference.** They are matched by opposite amount within five days.
- **Linking only sees files extracted in the same run.** Importing one new statement will not link it to entries already in the ledger.
- **E-transfers and unknown accounts stay in `Expenses:FIXME`.**

## Adding an institution

1. Note the layouts over the years and dump word positions from an old and a new statement.
2. Write an importer on `BaseImporter` (or the institution's base class), with rules for its transfers.
3. Make it reconcile against the statement's own balances.
4. Add made-up data tests, then check every real file.
5. Update this README.

## Acknowledgments
* Parts of this codebase were generated or optimized using [Anthropic's Claude](https://anthropic.com).