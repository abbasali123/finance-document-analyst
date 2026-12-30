"""Pydantic models: LLM structured outputs and API payloads."""

from __future__ import annotations

from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, Field

CATEGORIES = [
    "Groceries", "Dining", "Transport", "Utilities", "Rent", "Shopping", "Entertainment",
    "Health", "Travel", "Subscriptions", "Income", "Transfers", "Fees", "Other",
]  # fmt: skip


# ---------------- LLM structured outputs ----------------
class ExtractedTransaction(BaseModel):
    date: date
    description: str = Field(description="Merchant / payee text as printed on the document")
    amount: float = Field(description="Negative for money spent, positive for money received")


class ExtractedDocument(BaseModel):
    """Structured extraction from a statement, invoice or receipt."""

    doc_type: Literal["statement", "invoice", "receipt", "other"] = "statement"
    transactions: list[ExtractedTransaction] = Field(default_factory=list)


class CategoryAssignment(BaseModel):
    index: int
    category: str


class CategoryBatch(BaseModel):
    assignments: list[CategoryAssignment]


class QuerySpec(BaseModel):
    """A natural-language question turned into a safe, structured query (never raw SQL/code)."""

    intent: Literal["analytics", "document"] = "analytics"
    metric: Literal[
        "total_spend", "total_income", "net", "count", "average",
        "top_merchants", "by_category", "by_month", "list",
    ] = "total_spend"  # fmt: skip
    date_from: date | None = None
    date_to: date | None = None
    category: str | None = None
    merchant: str | None = None
    min_amount: float | None = None
    max_amount: float | None = None
    limit: int = Field(5, ge=1, le=50)


class Narration(BaseModel):
    text: str


# ---------------- API payloads ----------------
class DocumentOut(BaseModel):
    id: int
    filename: str
    kind: str
    status: str
    n_transactions: int
    n_duplicates: int
    warnings: list[str]
    created_at: datetime


class TransactionOut(BaseModel):
    id: int
    document_id: int
    date: date
    description: str
    merchant: str
    amount: float
    currency: str
    category: str
    category_source: str
    is_anomaly: bool
    anomaly_reason: str | None


class TransactionPage(BaseModel):
    total: int
    items: list[TransactionOut]


class CategoryPatch(BaseModel):
    category: str


class Totals(BaseModel):
    spend: float
    income: float
    net: float
    count: int


class CategoryTotal(BaseModel):
    category: str
    spend: float
    share: float


class MonthTotal(BaseModel):
    month: str
    spend: float
    income: float
    net: float


class MerchantTotal(BaseModel):
    merchant: str
    spend: float
    count: int


class Summary(BaseModel):
    totals: Totals
    by_category: list[CategoryTotal]
    by_month: list[MonthTotal]
    top_merchants: list[MerchantTotal]
    anomalies: int
    first_date: date | None = None
    last_date: date | None = None


class CategoryDelta(BaseModel):
    category: str
    a: float
    b: float
    change: float
    change_pct: float | None


class Comparison(BaseModel):
    a: str
    b: str
    spend_a: float
    spend_b: float
    change: float
    change_pct: float | None
    categories: list[CategoryDelta]


class MonthlyReport(BaseModel):
    month: str
    totals: Totals
    by_category: list[CategoryTotal]
    top_merchants: list[MerchantTotal]
    previous: Comparison | None = None
    anomalies: list[TransactionOut]
    narrative: str


class AskIn(BaseModel):
    question: str = Field(min_length=3, max_length=500)


class Citation(BaseModel):
    document_id: int
    filename: str
    snippet: str
    score: float


class AskOut(BaseModel):
    question: str
    intent: str
    answer: str
    spec: QuerySpec
    columns: list[str] = Field(default_factory=list)
    rows: list[list] = Field(default_factory=list)
    citations: list[Citation] = Field(default_factory=list)
