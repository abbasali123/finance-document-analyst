from datetime import date

import pandas as pd

from finance_analyst import analytics
from finance_analyst.schemas import QuerySpec


def frame(rows):
    df = pd.DataFrame(rows, columns=["id", "date", "merchant", "amount", "category"])
    df["date"] = pd.to_datetime(df["date"])
    df["description"] = df["merchant"]
    df["document_id"] = 1
    df["is_anomaly"] = False
    df["month"] = df["date"].dt.strftime("%Y-%m")
    return df


ROWS = [
    (1, "2025-01-01", "Employer", 3000.0, "Income"),
    (2, "2025-01-02", "Store", -100.0, "Groceries"),
    (3, "2025-01-03", "Cafe", -10.0, "Dining"),
    (4, "2025-02-02", "Store", -150.0, "Groceries"),
    (5, "2025-02-03", "Bank", -500.0, "Transfers"),
]


def test_totals_exclude_income_and_transfers_from_spend():
    t = analytics.totals(frame(ROWS))
    assert (t.spend, t.income, t.net) == (260.0, 3000.0, 2740.0)


def test_compare_months():
    c = analytics.compare(frame(ROWS), "2025-01", "2025-02")
    assert c.spend_a == 110.0 and c.spend_b == 150.0 and c.change == 40.0
    assert c.categories[0].category == "Groceries" and c.categories[0].change_pct == 50.0


def test_run_query_filters():
    df = frame(ROWS)
    _, _, v = analytics.run_query(df, QuerySpec(metric="total_spend", category="Groceries"))
    assert v == 250.0
    spec = QuerySpec(metric="count", date_from=date(2025, 2, 1), date_to=date(2025, 2, 28))
    assert analytics.run_query(df, spec)[1] == [[2]]
    _, rows, _ = analytics.run_query(df, QuerySpec(metric="top_merchants", limit=1))
    assert rows[0][0] == "Store"


def test_anomaly_rules():
    rows = [(i, f"2025-01-{i:02d}", "Cafe", -10.0 - i % 3, "Dining") for i in range(1, 9)]
    rows.append((20, "2025-01-20", "Cafe", -400.0, "Dining"))  # outlier
    rows += [(21, "2025-01-21", "Gym", -30.0, "Health"), (22, "2025-01-22", "Gym", -30.0, "Health")]
    found = analytics.detect_anomalies(frame(rows))
    assert "typical Dining" in found[20]
    assert found[22] == "possible duplicate charge"
    assert 1 not in found


def test_month_bounds():
    assert analytics.month_bounds("2025-02") == (date(2025, 2, 1), date(2025, 2, 28))
    assert analytics.previous_month("2025-01") == "2024-12"
