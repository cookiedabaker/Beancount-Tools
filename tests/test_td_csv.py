"""TD CSV tests with made-up data."""
import pytest

from importers.td_csv import read_csv

HEAD = "Date,Transaction Description,Withdrawals,Deposits,Balance\n"
ROWS = ["2025-01-02,AB123 TFR-TO C/C,10.00,,90.00\n",
        "2025-01-02,CIBC MC      X1,,5.00,95.00\n"]


def save(tmp_path, rows):
    path = tmp_path / "x.csv"
    path.write_text(HEAD + "".join(rows))
    return str(path)


@pytest.mark.parametrize("rows", [ROWS, ROWS[::-1]])
def test_either_row_order_reads_oldest_first(tmp_path, rows):
    result = read_csv(save(tmp_path, rows))
    assert [r["amount"] for r in result] == [-10, 5]
    assert result[1]["description"] == "CIBC MC X1"


def test_missing_row_is_caught(tmp_path):
    rows = ROWS + ["2025-01-03,SHOP,1.00,,50.00\n"]
    with pytest.raises(ValueError):
        read_csv(save(tmp_path, rows))
