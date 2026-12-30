"""Rule-based categorisation and merchant normalisation (the LLM only sees what rules miss)."""

from __future__ import annotations

import re

RULES: dict[str, list[str]] = {
    "Groceries": ["whole foods", "trader joe", "safeway", "kroger", "aldi", "costco", "grocery", "supermarket"],
    "Dining": ["starbucks", "mcdonald", "chipotle", "restaurant", "cafe", "coffee", "pizza", "doordash", "uber eats", "grubhub", "diner", "sushi"],
    "Transport": ["uber", "lyft", "shell", "chevron", "exxon", "gas station", "metro", "transit", "parking", "toll"],
    "Utilities": ["electric", "water bill", "internet", "comcast", "verizon", "at&t", "t-mobile", "pg&e", "utility"],
    "Rent": ["rent", "landlord", "property management"],
    "Shopping": ["amazon", "target", "walmart", "best buy", "ikea", "etsy", "apple store", "boutique"],
    "Entertainment": ["cinema", "amc", "steam", "ticketmaster", "concert", "theatre", "theater"],
    "Health": ["pharmacy", "cvs", "walgreens", "clinic", "dental", "hospital", "gym", "fitness"],
    "Travel": ["airlines", "delta", "united air", "airbnb", "hotel", "marriott", "expedia", "booking.com"],
    "Subscriptions": ["netflix", "spotify", "hulu", "disney+", "icloud", "adobe", "github", "chatgpt", "openai", "subscription"],
    "Income": ["payroll", "salary", "direct deposit", "dividend", "interest paid", "refund"],
    "Transfers": ["transfer", "zelle", "venmo", "paypal", "wire"],
    "Fees": ["fee", "overdraft", "atm", "service charge"],
}  # fmt: skip

_NOISE = re.compile(
    r"\b(pos|debit|card|purchase|payment|recurring|ach|online|checkcard|visa|mc|www|inc|llc)\b",
    re.I,
)


def categorize(description: str, amount: float) -> str | None:
    """Return a category if a keyword rule matches, else None."""
    text = description.lower()
    if amount > 0 and any(k in text for k in RULES["Income"]):
        return "Income"
    for category, words in RULES.items():
        if category == "Income":
            continue
        if any(w in text for w in words):
            return category
    if amount > 0:
        return "Income"
    return None


def merchant_of(description: str) -> str:
    """'POS DEBIT STARBUCKS #1234 SEATTLE WA' -> 'Starbucks'."""
    text = re.sub(r"[#*]\S*|\d+", " ", description)
    text = _NOISE.sub(" ", text)
    words = [w for w in re.split(r"[^A-Za-z&+'.]+", text) if len(w) > 1]
    return " ".join(w.capitalize() for w in words[:2]) or description.strip()[:40].title()
