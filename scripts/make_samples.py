"""Generate deterministic sample documents in data/samples (3 months of statements + 1 invoice)."""

import csv
import random
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "data" / "samples"
OUT.mkdir(parents=True, exist_ok=True)
rnd = random.Random(42)

GROCERY = ["WHOLE FOODS MARKET #123", "TRADER JOES #55", "SAFEWAY #4411"]
DINING = ["STARBUCKS #8821", "CHIPOTLE 1021", "DOORDASH*PIZZA", "LOCAL SUSHI BAR"]


def month_rows(
    y: int, m: int, extras: list[tuple[int, str, float]]
) -> list[tuple[str, str, float]]:
    rows = [(1, "ACME CORP PAYROLL DIRECT DEPOSIT", 4200.00), (1, "OAKWOOD PROPERTY MANAGEMENT RENT", -1650.00),
            (3, "NETFLIX.COM SUBSCRIPTION", -15.49), (3, "SPOTIFY USA", -10.99),
            (5, "COMCAST INTERNET", -79.99), (12, "PG&E ELECTRIC", -64 - rnd.randint(0, 30)),
            (8, "VERIZON WIRELESS", -55.00), (15, "FITNESS FIRST GYM", -39.00)]  # fmt: skip
    for _ in range(6):
        rows.append((rnd.randint(2, 27), rnd.choice(GROCERY), -round(rnd.uniform(35, 120), 2)))
    for _ in range(9):
        rows.append((rnd.randint(2, 28), rnd.choice(DINING), -round(rnd.uniform(6, 38), 2)))
    for _ in range(4):
        rows.append((rnd.randint(2, 28), "SHELL OIL 5521", -round(rnd.uniform(30, 55), 2)))
    for _ in range(3):
        rows.append((rnd.randint(2, 28), "UBER *TRIP", -round(rnd.uniform(8, 28), 2)))
    for _ in range(3):
        rows.append((rnd.randint(2, 28), "AMAZON MKTPLACE", -round(rnd.uniform(12, 70), 2)))
    rows += extras
    return sorted((f"{y}-{m:02d}-{d:02d}", desc, amt) for d, desc, amt in rows)


months = {
    1: [(20, "CVS PHARMACY #1020", -23.40)],
    2: [(14, "STARBUCKS #8821", -6.75), (14, "STARBUCKS #8821", -6.75), (22, "SAFEWAY #4411", -88.10)],
    3: [(9, "LUXURY WATCH BOUTIQUE", -1899.00), (18, "DELTA AIRLINES", -412.60), (21, "ATM WITHDRAWAL FEE", -3.50)],
}  # fmt: skip
for m, extra in months.items():
    with open(OUT / f"checking_2025-{m:02d}.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["Date", "Description", "Amount"])
        w.writerows(month_rows(2025, m, extra))

(OUT / "invoice_brightside_dental.txt").write_text(
    """INVOICE #BD-20418
From: Brightside Dental Group
Invoice date: 2025-03-12
Bill to: Alex Morgan

Description                     Amount
Routine cleaning and exam       $185.00
X-rays (full series)            $120.00

Total due: $305.00

Payment terms: Net 30. A late fee of 1.5% per month applies to balances unpaid after 2025-04-11.
Questions? Call 555-0142 or email billing@brightside-dental.example.
"""
)
print("wrote samples to", OUT)
