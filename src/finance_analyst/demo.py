"""Offline stand-in model: deterministic structured outputs for every LLM step.

It lets extraction, categorisation, question answering and reports run without an API key.
Numbers still come from pandas; this only plays the language part. It is not a model of LLM quality.
"""

from __future__ import annotations

import json
import re
from datetime import date
from typing import Any

from finance_analyst.analytics import month_bounds
from finance_analyst.schemas import (
    CATEGORIES,
    CategoryAssignment,
    CategoryBatch,
    ExtractedDocument,
    ExtractedTransaction,
    Narration,
    QuerySpec,
)

MONTHS = ["january", "february", "march", "april", "may", "june", "july", "august",
          "september", "october", "november", "december"]  # fmt: skip
LINE = re.compile(r"(\d{4}-\d{2}-\d{2})\s+(.+?)\s+(-?)\$?([\d,]+\.\d{2})\s*(CR|DR)?\s*$", re.M)


def _text(messages: Any) -> str:
    if isinstance(messages, str):
        return messages
    return "\n".join(str(getattr(m, "content", m)) for m in messages)


def _tag(text: str, tag: str) -> str:
    """Content of the LAST <tag>…</tag> block (system prompts also mention the tag names)."""
    end = text.rfind(f"</{tag}>")
    start = text.rfind(f"<{tag}>", 0, end if end >= 0 else None)
    if start < 0 or end < 0:
        return ""
    return text[start + len(tag) + 2 : end].strip("\n")


def _money(v: float) -> str:
    return f"${abs(v):,.2f}"


class _Structured:
    def __init__(self, schema: type) -> None:
        self.schema = schema

    def invoke(self, messages: Any, *_: Any, **__: Any) -> Any:
        text = _text(messages)
        if self.schema is ExtractedDocument:
            return self._extract(_tag(text, "document"))
        if self.schema is CategoryBatch:
            idx = [int(m.group(1)) for m in re.finditer(r"^(\d+) \|", _tag(text, "document"), re.M)]
            return CategoryBatch(
                assignments=[CategoryAssignment(index=i, category="Other") for i in idx]
            )
        if self.schema is QuerySpec:
            return self._plan(text)
        return self._narrate(text)

    # ---- extraction
    def _extract(self, doc: str) -> ExtractedDocument:
        txs = []
        for m in LINE.finditer(doc):
            d, desc, neg, amt, tag = m.groups()
            if re.search(r"balance|total", desc, re.I):
                continue
            value = float(amt.replace(",", ""))
            sign = -1 if (neg or tag == "DR") else 1
            txs.append(
                ExtractedTransaction(
                    date=date.fromisoformat(d), description=desc.strip(), amount=sign * value
                )
            )
        if not txs and re.search(r"invoice", doc, re.I):
            tot = re.search(r"total\s+due:?\s*\$?([\d,]+\.\d{2})", doc, re.I)
            when = re.search(r"(?:invoice\s+date|date):?\s*(\d{4}-\d{2}-\d{2})", doc, re.I)
            vendor = re.search(r"^(?:from|vendor):?\s*(.+)$", doc, re.I | re.M)
            if tot and when:
                txs.append(ExtractedTransaction(
                    date=date.fromisoformat(when.group(1)),
                    description=f"Invoice {vendor.group(1).strip() if vendor else ''}".strip(),
                    amount=-float(tot.group(1).replace(",", "")),
                ))  # fmt: skip
        kind = "invoice" if re.search(r"invoice", doc, re.I) and len(txs) <= 1 else "statement"
        return ExtractedDocument(doc_type=kind, transactions=txs)

    # ---- question planning
    def _plan(self, text: str) -> QuerySpec:
        q = _tag(text, "question").lower()
        covers = re.search(r"Data covers: (\d{4})-", text)
        year = int(covers.group(1)) if covers else date.today().year
        spec = QuerySpec()
        if re.search(
            r"\b(invoice|contract|terms|document|statement say|what does)\b", q
        ) and re.search(r"\b(say|terms|due|clause|wording|payment|policy|address|mention)\b", q):
            spec.intent = "document"
            return spec
        for i, name in enumerate(MONTHS, 1):
            if re.search(rf"\b{name}\b", q):
                spec.date_from, spec.date_to = month_bounds(f"{year}-{i:02d}")
                break
        for cat in CATEGORIES:
            if re.search(rf"\b{cat.lower()}\b", q):
                spec.category = cat
        for cat, words in {"Dining": ["restaurants", "coffee", "eating out"], "Subscriptions": ["subscription"],
                           "Transport": ["gas", "fuel", "rideshare"], "Groceries": ["grocery"]}.items():  # fmt: skip
            if any(w in q for w in words) and not spec.category:
                spec.category = cat
        known = re.search(r"Known merchants: (.*)", text)
        if known and not spec.category:
            for mname in [x.strip() for x in known.group(1).split(",") if x.strip()]:
                if mname.lower() in q:
                    spec.merchant = mname
                    break
        lim = re.search(r"\b(?:top|largest|biggest)\s+(\d+)\b", q)
        if lim:
            spec.limit = min(int(lim.group(1)), 50)
        if re.search(
            r"\b(top|most)\b.*\b(merchant|vendor|store|shop|place)s?\b|\bwhere .* (most|spend)", q
        ):
            spec.metric = "top_merchants"
        elif re.search(r"by category|breakdown|categories", q):
            spec.metric = "by_category"
        elif re.search(r"by month|each month|per month|trend|monthly", q):
            spec.metric = "by_month"
        elif re.search(r"how many|number of|count", q):
            spec.metric = "count"
        elif "average" in q or "typical" in q:
            spec.metric = "average"
        elif re.search(r"income|earn|salary|paid me|deposit", q):
            spec.metric = "total_income"
        elif re.search(r"\b(net|saved|saving)\b", q):
            spec.metric = "net"
        elif re.search(r"\b(list|show|largest|biggest|recent|transactions)\b", q):
            spec.metric = "list"
        return spec

    # ---- narration
    def _narrate(self, text: str) -> Narration:
        system = text.split("\n", 1)[0] if text.startswith("ROLE") else text
        if "ROLE: REPORT" in text:
            f = json.loads(_tag(text, "result"))
            parts = [
                f"In {f['month']} you spent {_money(f['spend'])} and received {_money(f['income'])}."
            ]
            if f.get("top_categories"):
                top = ", ".join(
                    f"{c['category']} ({_money(c['spend'])})" for c in f["top_categories"][:3]
                )
                parts.append(f"The largest categories were {top}.")
            if f.get("change_pct") is not None:
                way = "up" if f["change"] > 0 else "down"
                parts.append(
                    f"Spending is {way} {abs(f['change_pct']):.1f}% ({_money(f['change'])}) versus {f['previous']}."
                )
            if f.get("anomalies"):
                parts.append(f"{f['anomalies']} transaction(s) look unusual and are worth a check.")
            return Narration(text=" ".join(parts))
        if "ROLE: DOC ANSWER" in text:
            m = re.search(r"\[([^\]]+)\]\n(.*?)(?:\n\n\[|\n</context>)", text, re.S)
            if not m:
                return Narration(text="I could not find that in the uploaded documents.")
            snippet = " ".join(m.group(2).split())[:300]
            return Narration(text=f"According to {m.group(1)}: {snippet}")
        del system
        res = json.loads(_tag(text, "result"))
        cols, rows = res["columns"], res["rows"]
        if not rows:
            return Narration(text="No transactions matched that question.")
        if len(cols) == 1:
            label = {
                "total_spend": "You spent",
                "total_income": "You received",
                "net": "Your net cash flow was",
                "average": "The average expense was",
            }.get(cols[0])
            v = rows[0][0]
            return Narration(
                text=f"{label} {_money(v)}."
                if label
                else f"There were {int(v)} matching transactions."
            )
        first = rows[0]
        return Narration(
            text=f"Found {len(rows)} result(s); the first is {first[0]} ({', '.join(str(c) for c in first[1:])})."
        )


class DemoLLM:
    def with_structured_output(self, schema: type, **_: Any) -> _Structured:
        return _Structured(schema)
