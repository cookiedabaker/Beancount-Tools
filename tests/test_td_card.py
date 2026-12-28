"""Credit card parser tests with made-up data."""
from datetime import date

from importers.td_card import read_statement


def line(y, *items):
    return [(x, y, x + 20, y + 8, t, 0, 0, 0) for x, t in items]


def words(x, y, sentence):
    return line(y, *[(x + i * 12, t) for i, t in enumerate(sentence.split())])


PAGE_1 = (
    words(47, 153, "STATEMENT PERIOD:")
    + words(130, 154, "December 13, 2025 to January 12, 2026")
    + words(140, 193, "PREVIOUS STATEMENT BALANCE") + line(193, (306, "$100.00"))
    + line(211.6, (47, "DEC"), (63, "12"), (95, "DEC"), (111, "15"), (322, "$10.00"))
    + words(140, 212.6, "SHOP")
    + words(140, 222.6, "FOREIGN CURRENCY 7.00 USD")
    + words(361, 228, "sidebar text")
    + words(140, 232.6, "@ EXCHANGE RATE 1.42857")
    + line(250, (47, "JAN"), (65, "2"), (95, "JAN"), (113, "3"), (310, "-$100.00"))
    + words(140, 251, "PAYMENT - THANK YOU")
    + line(270, (311, "Continued"))
    + line(511.4, (523, "$10.00")) + line(514.3, (361, "NEW"), (382, "BALANCE"))
)


def test_statement_reconciles_and_reads_details():
    statement = read_statement([PAGE_1])
    first, payment = statement["rows"]
    assert first["description"] == "SHOP"
    assert first["foreign_amount"] == "7.00 USD"
    assert first["transaction_date"] == date(2025, 12, 12)
    assert first["posting_date"] == date(2025, 12, 15)
    assert payment["posting_date"] == date(2026, 1, 3)
    assert payment["amount"] == -100


def test_margin_code_beside_a_row_is_ignored():
    page = PAGE_1 + line(211.6, (10, "1234567"))
    assert len(read_statement([page])["rows"]) == 2
