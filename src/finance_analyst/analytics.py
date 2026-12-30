"""All numbers come from pandas over the transaction table, never from the LLM."""

from __future__ import annotations

from datetime import date

import pandas as pd

from finance_analyst.schemas import (
    CategoryDelta,
    CategoryTotal,
    Comparison,
    MerchantTotal,
    MonthTotal,
    QuerySpec,
    Summary,
    Totals,
)

COLUMNS = [
    "id",
    "document_id",
    "date",
    "description",
    "merchant",
    "amount",
    "category",
    "is_anomaly",
]


def to_frame(rows: list) -> pd.DataFrame:
    df = pd.DataFrame(
        [
            {
                "id": r.id, "document_id": r.document_id, "date": pd.Timestamp(r.date),
                "description": r.description, "merchant": r.merchant, "amount": r.amount,
                "category": r.category, "is_anomaly": r.is_anomaly,
            }
            for r in rows
        ],
        columns=COLUMNS,
    )  # fmt: skip
    df["date"] = pd.to_datetime(df["date"])
    df["month"] = df["date"].dt.strftime("%Y-%m")
    return df


def _spend(df: pd.DataFrame) -> pd.Series:
    """Expenses as positive numbers; income and transfers excluded from 'spend'."""
    m = (df["amount"] < 0) & (~df["category"].isin(["Transfers"]))
    return (-df["amount"]).where(m, 0.0)


def totals(df: pd.DataFrame) -> Totals:
    spend = float(_spend(df).sum())
    income = float(df.loc[df["amount"] > 0, "amount"].sum())
    return Totals(
        spend=round(spend, 2), income=round(income, 2), net=round(income - spend, 2), count=len(df)
    )


def by_category(df: pd.DataFrame) -> list[CategoryTotal]:
    s = _spend(df).groupby(df["category"]).sum()
    s = s[s > 0].sort_values(ascending=False)
    total = float(s.sum()) or 1.0
    return [
        CategoryTotal(category=c, spend=round(float(v), 2), share=round(float(v) / total, 4))
        for c, v in s.items()
    ]


def by_month(df: pd.DataFrame) -> list[MonthTotal]:
    out = []
    for month, g in df.groupby("month"):
        t = totals(g)
        out.append(MonthTotal(month=str(month), spend=t.spend, income=t.income, net=t.net))
    return sorted(out, key=lambda m: m.month)


def top_merchants(df: pd.DataFrame, n: int = 5) -> list[MerchantTotal]:
    sp = _spend(df)
    g = df.assign(_s=sp)[sp > 0].groupby("merchant").agg(spend=("_s", "sum"), count=("_s", "size"))
    g = g.sort_values("spend", ascending=False).head(n)
    return [
        MerchantTotal(merchant=str(m), spend=round(float(r.spend), 2), count=int(r["count"]))
        for m, r in g.iterrows()
    ]


def summary(df: pd.DataFrame) -> Summary:
    return Summary(
        totals=totals(df),
        by_category=by_category(df),
        by_month=by_month(df),
        top_merchants=top_merchants(df, 8),
        anomalies=int(df["is_anomaly"].sum()) if len(df) else 0,
        first_date=df["date"].min().date() if len(df) else None,
        last_date=df["date"].max().date() if len(df) else None,
    )


def _pct(a: float, b: float) -> float | None:
    return round((b - a) / a * 100, 1) if a else None


def compare(df: pd.DataFrame, a: str, b: str) -> Comparison:
    da, db = df[df["month"] == a], df[df["month"] == b]
    ca = {c.category: c.spend for c in by_category(da)}
    cb = {c.category: c.spend for c in by_category(db)}
    deltas = [
        CategoryDelta(category=c, a=ca.get(c, 0.0), b=cb.get(c, 0.0),
                      change=round(cb.get(c, 0.0) - ca.get(c, 0.0), 2),
                      change_pct=_pct(ca.get(c, 0.0), cb.get(c, 0.0)))
        for c in sorted(set(ca) | set(cb))
    ]  # fmt: skip
    deltas.sort(key=lambda d: abs(d.change), reverse=True)
    sa, sb = totals(da).spend, totals(db).spend
    return Comparison(a=a, b=b, spend_a=sa, spend_b=sb, change=round(sb - sa, 2),
                      change_pct=_pct(sa, sb), categories=deltas)  # fmt: skip


def previous_month(month: str) -> str:
    y, m = int(month[:4]), int(month[5:7])
    return f"{y - 1}-12" if m == 1 else f"{y}-{m - 1:02d}"


# ---------------- anomalies ----------------
def detect_anomalies(
    df: pd.DataFrame, mad_threshold: float = 3.5, min_amount: float = 50.0
) -> dict[int, str]:
    """Return {transaction_id: reason}. Three transparent rules:
    1. robust outlier within its category (median + k * scaled MAD)
    2. duplicate charge: same merchant and amount within 3 days
    3. large first-time merchant: only seen once and > 3x the median expense
    """
    reasons: dict[int, list[str]] = {}
    exp = df[(df["amount"] < 0) & (df["category"] != "Transfers")].copy()
    if exp.empty:
        return {}
    exp["spend"] = -exp["amount"]

    for cat, g in exp.groupby("category"):
        if len(g) < 5:
            continue
        med = g["spend"].median()
        mad = (g["spend"] - med).abs().median() * 1.4826
        mad = mad or max(med * 0.1, 1.0)
        for _, r in g.iterrows():
            z = (r["spend"] - med) / mad
            if z > mad_threshold and r["spend"] >= min_amount:
                reasons.setdefault(int(r["id"]), []).append(
                    f"{r['spend'] / med:.1f}x the typical {cat} charge (${med:,.0f})"
                )

    for (_, _), g in exp.groupby(["merchant", "spend"]):
        if len(g) < 2:
            continue
        g = g.sort_values("date")
        dates = g["date"].tolist()
        for i in range(1, len(g)):
            if (dates[i] - dates[i - 1]).days <= 3 and g.iloc[i]["spend"] >= 5:
                reasons.setdefault(int(g.iloc[i]["id"]), []).append("possible duplicate charge")

    overall = exp["spend"].median()
    counts = exp["merchant"].value_counts()
    for _, r in exp.iterrows():
        if counts[r["merchant"]] == 1 and r["spend"] > 3 * overall and r["spend"] >= min_amount * 2:
            reasons.setdefault(int(r["id"]), []).append("large purchase from a first-time merchant")
    return {i: "; ".join(dict.fromkeys(rs)) for i, rs in reasons.items()}


# ---------------- natural-language query execution ----------------
def apply_filters(df: pd.DataFrame, spec: QuerySpec) -> pd.DataFrame:
    if spec.date_from:
        df = df[df["date"] >= pd.Timestamp(spec.date_from)]
    if spec.date_to:
        df = df[df["date"] <= pd.Timestamp(spec.date_to)]
    if spec.category:
        df = df[df["category"].str.lower() == spec.category.lower()]
    if spec.merchant:
        needle = spec.merchant.lower()
        df = df[df["merchant"].str.lower().str.contains(needle, regex=False)
                | df["description"].str.lower().str.contains(needle, regex=False)]  # fmt: skip
    if spec.min_amount is not None:
        df = df[df["amount"].abs() >= spec.min_amount]
    if spec.max_amount is not None:
        df = df[df["amount"].abs() <= spec.max_amount]
    return df


def run_query(
    df: pd.DataFrame, spec: QuerySpec
) -> tuple[list[str], list[list], float | int | None]:
    """Execute a QuerySpec. Returns (columns, rows, scalar)."""
    f = apply_filters(df, spec)
    m = spec.metric
    if m in ("total_spend", "total_income", "net", "count", "average"):
        t = totals(f)
        if m == "average":
            sp = _spend(f)
            value = round(float(sp[sp > 0].mean()), 2) if (sp > 0).any() else 0.0
        else:
            value = {
                "total_spend": t.spend,
                "total_income": t.income,
                "net": t.net,
                "count": t.count,
            }[m]
        return [m], [[value]], value
    if m == "top_merchants":
        rows = [[x.merchant, x.spend, x.count] for x in top_merchants(f, spec.limit)]
        return ["merchant", "spend", "count"], rows, None
    if m == "by_category":
        return (
            ["category", "spend", "share"],
            [[c.category, c.spend, c.share] for c in by_category(f)],
            None,
        )
    if m == "by_month":
        return (
            ["month", "spend", "income"],
            [[x.month, x.spend, x.income] for x in by_month(f)],
            None,
        )
    rows = f.sort_values("date", ascending=False).head(spec.limit)
    return (
        ["date", "description", "amount", "category"],
        [
            [r["date"].date().isoformat(), r["description"], float(r["amount"]), r["category"]]
            for _, r in rows.iterrows()
        ],
        None,
    )


def month_bounds(month: str) -> tuple[date, date]:
    y, m = int(month[:4]), int(month[5:7])
    start = date(y, m, 1)
    end = date(y + (m == 12), 1 if m == 12 else m + 1, 1)
    return start, (pd.Timestamp(end) - pd.Timedelta(days=1)).date()
