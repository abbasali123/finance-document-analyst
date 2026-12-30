import pytest

from finance_analyst.categories import categorize, merchant_of
from finance_analyst.errors import ValidationError
from finance_analyst.parsing import parse_upload


def test_csv_amount_column():
    csv = b"Date,Description,Amount\n2025-01-02,STARBUCKS #12,-5.40\n2025-01-03,PAYROLL,2000\n"
    p = parse_upload("a.csv", csv, 10)
    assert [t.amount for t in p.transactions] == [-5.40, 2000.0]


def test_csv_debit_credit_columns_and_parentheses():
    csv = b"Posted Date,Memo,Debit,Credit\n01/05/2025,GROCERY,42.10,\n01/06/2025,REFUND,,10.00\n"
    p = parse_upload("b.csv", csv, 10)
    assert [t.amount for t in p.transactions] == [-42.10, 10.0]
    csv2 = b"Date,Description,Amount\n2025-01-02,X,(12.50)\n"
    assert parse_upload("c.csv", csv2, 10).transactions[0].amount == -12.50


def test_csv_bad_rows_are_skipped_with_warning():
    csv = b"Date,Description,Amount\nnot-a-date,X,1\n2025-01-02,Y,-3\n"
    p = parse_upload("d.csv", csv, 10)
    assert len(p.transactions) == 1 and "skipped" in p.warnings[0]


@pytest.mark.parametrize(
    ("name", "data"),
    [("x.exe", b"1"), ("x.csv", b""), ("x.csv", b"a,b\n1,2\n"), ("x.pdf", b"not a pdf")],
)
def test_rejects_bad_uploads(name, data):
    with pytest.raises(ValidationError):
        parse_upload(name, data, 10)


def test_size_limit():
    with pytest.raises(ValidationError):
        parse_upload("a.txt", b"x" * (2 * 1024 * 1024), 1)


def test_categorize_and_merchant():
    assert categorize("WHOLE FOODS MARKET #1", -10) == "Groceries"
    assert categorize("ACME PAYROLL", 100) == "Income"
    assert categorize("MYSTERY SHOP", -10) is None
    assert categorize("MYSTERY CREDIT", 10) == "Income"
    assert merchant_of("POS DEBIT STARBUCKS #1234 SEATTLE WA").startswith("Starbucks")
