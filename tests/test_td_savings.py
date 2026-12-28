"""Tests for the four known issues, using made-up data. Run from the repo root:
    python -m pytest tests/test_td_savings.py
"""
from datetime import date

from beancount.core import data

from importers.td import (TDSavingsImporter, TD_SAVINGS_LAYOUT_PRE2020,
                          TD_SAVINGS_LAYOUT_POST2020)
from pdf2csv import extract_transactions_from_pdf


def word(x, y, text):
    return (x, y, x + 4 * len(text), y + 8, text, 0, 0, 0)


# DEC 29/17 - JAN 31/18: opening 1,000.00, one 50.00 deposit
PAGE = [[
    word(430, 260, "DEC"), word(446, 260, "29/17"), word(470, 260, "-"),
    word(478, 260, "JAN"), word(494, 260, "31/18"),
    word(10, 320, "BALANCE"), word(50, 320, "FORWARD"),
    word(400, 320, "DEC29"), word(470, 320, "1,000.00"),
    word(10, 340, "DEPOSIT"), word(330, 340, "50.00"),
    word(400, 340, "JAN05"), word(470, 340, "1,050.00"),
]]


def make_importer(monkeypatch):
    imp = TDSavingsImporter("Assets:TD:Savings")
    monkeypatch.setattr(imp, "_get_page_words", lambda path: PAGE)
    monkeypatch.setattr(imp, "_get_layout", lambda path: TD_SAVINGS_LAYOUT_PRE2020)
    return imp


def balances(imp):
    return {e.date: e.amount.number for e in imp.extract("x.pdf", [])
            if isinstance(e, data.Balance)}


def test_fragmented_layout_does_not_crash():
    page = [[word(10, 320, "DEPOSIT"), word(420, 320, "JAN"), word(432, 320, "05")]]
    rows, _ = extract_transactions_from_pdf(page, TD_SAVINGS_LAYOUT_POST2020)
    assert rows[0]["date"] == "JAN05"


def test_opening_balance_is_dated_next_day(monkeypatch):
    assert balances(make_importer(monkeypatch)).get(date(2017, 12, 30)) == 1000


def test_closing_balance_is_asserted(monkeypatch):
    assert balances(make_importer(monkeypatch)).get(date(2018, 1, 6)) == 1050


def test_archive_date_is_period_end(monkeypatch):
    assert make_importer(monkeypatch).date("x.pdf") == date(2018, 1, 31)


def test_overdrawn_balance_is_negative():
    assert TDSavingsImporter("Assets:TD:Savings")._parse_amount("9.50OD") == -9.5


def test_footer_below_table_is_ignored():
    page = [PAGE[0] + [word(10, 360, "Overdraft"), word(50, 360, "Limit"),
                       word(400, 360, "eriod")]]
    rows, _ = extract_transactions_from_pdf(page, TD_SAVINGS_LAYOUT_PRE2020)
    assert len(rows) == 2


def test_duplicate_detection_is_off():
    from importers.td import TDImporterBase
    assert "deduplicate" in vars(TDImporterBase)


def test_only_own_transfers_go_to_transfer_account():
    imp = TDSavingsImporter("Assets:TD:Savings", own_numbers=["0000-1234567"])
    assert imp.counter_account("AB123 TFR-TO 1234567") == imp.TRANSFER_ACCOUNT
    assert imp.counter_account("AB123 TFR-TO C/C") == imp.TRANSFER_ACCOUNT
    assert imp.counter_account("AB123 TFR-FR 7654321") == imp.UNKNOWN_ACCOUNT
    assert imp.counter_account("E-TRANSFER ***abc") == imp.UNKNOWN_ACCOUNT
