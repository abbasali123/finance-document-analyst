"""Application service: ingest, query, analytics and reports."""

from __future__ import annotations

import hashlib
import json
import logging
from collections import Counter
from datetime import date
from typing import Any

import pandas as pd
from langchain_core.messages import HumanMessage, SystemMessage
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from finance_analyst import analytics, prompts
from finance_analyst.categories import merchant_of
from finance_analyst.config import Settings
from finance_analyst.db import Chunk, Document, Transaction
from finance_analyst.embeddings import chunk_text
from finance_analyst.errors import NotFoundError, ValidationError
from finance_analyst.graph import build_ingest_graph
from finance_analyst.parsing import parse_upload
from finance_analyst.qa_graph import ChunkRow, build_qa_graph
from finance_analyst.schemas import (
    CATEGORIES,
    AskOut,
    Comparison,
    DocumentOut,
    MonthlyReport,
    Narration,
    Summary,
    TransactionOut,
    TransactionPage,
)

log = logging.getLogger(__name__)


class FinanceService:
    def __init__(
        self, settings: Settings, session_factory: sessionmaker[Session], llm: Any, embedder: Any
    ) -> None:
        self._s = settings
        self._sf = session_factory
        self._llm = llm
        self._embedder = embedder
        self._graph = build_ingest_graph(llm)
        self._qa = build_qa_graph(
            {"llm": llm, "embedder": embedder, "frame": self._frame, "chunks": self._chunk_rows}
        )

    # ------------------------------------------------------------ ingest
    def ingest(self, filename: str, data: bytes) -> DocumentOut:
        parsed = parse_upload(filename, data, self._s.max_upload_mb)
        state = self._graph.invoke(
            {"filename": filename, "parsed": parsed, "warnings": list(parsed.warnings)}
        )
        txs, cats, sources = state["txs"], state["categories"], state["sources"]
        kind = state.get("doc_type") or ("statement" if parsed.ext == ".csv" else "other")
        warnings = list(state.get("warnings", []))

        with self._sf() as s:
            existing = set(s.scalars(select(Transaction.fingerprint)))
            doc = Document(filename=filename[:255], kind=kind, warnings=warnings)
            s.add(doc)
            s.flush()
            seen: Counter[str] = Counter()
            dupes = added = 0
            for t, cat, src in zip(txs, cats, sources, strict=True):
                key = f"{t.date}|{t.description.lower()}|{t.amount:.2f}"
                seen[key] += 1
                fp = hashlib.sha256(f"{key}|{seen[key]}".encode()).hexdigest()
                if fp in existing:
                    dupes += 1
                    continue
                existing.add(fp)
                s.add(Transaction(
                    document_id=doc.id, fingerprint=fp, date=t.date, description=t.description[:300],
                    merchant=merchant_of(t.description), amount=round(t.amount, 2),
                    currency=self._s.currency, category=cat, category_source=src,
                ))  # fmt: skip
                added += 1
            doc.n_transactions, doc.n_duplicates = added, dupes
            if dupes:
                doc.warnings = [
                    *warnings,
                    f"{dupes} transaction(s) were already imported and skipped.",
                ]
            try:
                pieces = chunk_text(parsed.text)
                vectors = self._embedder.embed_documents(pieces) if pieces else []
                for i, (txt, vec) in enumerate(zip(pieces, vectors, strict=True)):
                    s.add(
                        Chunk(
                            document_id=doc.id,
                            position=i,
                            text=txt,
                            embedding=list(map(float, vec)),
                        )
                    )
            except Exception as exc:
                log.warning("embedding failed: %s", exc)
                doc.warnings = [*doc.warnings, "Document text could not be indexed for search."]
            s.commit()
            out = self._doc_out(doc)
        self.refresh_anomalies()
        return out

    def delete_document(self, doc_id: int) -> None:
        with self._sf() as s:
            doc = s.get(Document, doc_id)
            if doc is None:
                raise NotFoundError(f"Document {doc_id} not found.")
            s.delete(doc)
            s.commit()
        self.refresh_anomalies()

    def refresh_anomalies(self) -> int:
        """Recompute anomaly flags over the whole dataset (rules are relative to history)."""
        with self._sf() as s:
            rows = list(s.scalars(select(Transaction)))
            if not rows:
                return 0
            found = analytics.detect_anomalies(
                analytics.to_frame(rows), self._s.anomaly_mad_threshold, self._s.anomaly_min_amount
            )
            for r in rows:
                r.is_anomaly = r.id in found
                r.anomaly_reason = found.get(r.id)
            s.commit()
            return len(found)

    # ------------------------------------------------------------ queries
    def list_documents(self) -> list[DocumentOut]:
        with self._sf() as s:
            return [
                self._doc_out(d) for d in s.scalars(select(Document).order_by(Document.id.desc()))
            ]

    def list_transactions(
        self, month: str | None = None, category: str | None = None, q: str | None = None,
        anomalies_only: bool = False, limit: int = 100, offset: int = 0,
    ) -> TransactionPage:  # fmt: skip
        with self._sf() as s:
            stmt = select(Transaction)
            if month:
                start, end = analytics.month_bounds(month)
                stmt = stmt.where(Transaction.date >= start, Transaction.date <= end)
            if category:
                stmt = stmt.where(Transaction.category == category)
            if q:
                like = f"%{q.lower()}%"
                stmt = stmt.where(
                    Transaction.description.ilike(like) | Transaction.merchant.ilike(like)
                )
            if anomalies_only:
                stmt = stmt.where(Transaction.is_anomaly.is_(True))
            rows = list(s.scalars(stmt.order_by(Transaction.date.desc(), Transaction.id.desc())))
            return TransactionPage(
                total=len(rows), items=[self._tx_out(r) for r in rows[offset : offset + limit]]
            )

    def set_category(self, tx_id: int, category: str) -> TransactionOut:
        if category not in CATEGORIES:
            raise ValidationError(f"Unknown category. Choose one of: {', '.join(CATEGORIES)}")
        with self._sf() as s:
            tx = s.get(Transaction, tx_id)
            if tx is None:
                raise NotFoundError(f"Transaction {tx_id} not found.")
            tx.category, tx.category_source = category, "user"
            s.commit()
        self.refresh_anomalies()
        with self._sf() as s:
            return self._tx_out(s.get(Transaction, tx_id))  # type: ignore[arg-type]

    def _frame(self) -> pd.DataFrame:
        with self._sf() as s:
            return analytics.to_frame(list(s.scalars(select(Transaction))))

    def summary(self, date_from: date | None = None, date_to: date | None = None) -> Summary:
        df = self._frame()
        if date_from:
            df = df[df["date"] >= pd.Timestamp(date_from)]
        if date_to:
            df = df[df["date"] <= pd.Timestamp(date_to)]
        return analytics.summary(df)

    def compare(self, a: str, b: str) -> Comparison:
        return analytics.compare(self._frame(), a, b)

    # ------------------------------------------------------------ natural language
    def _chunk_rows(self) -> list[ChunkRow]:
        with self._sf() as s:
            names = {d.id: d.filename for d in s.scalars(select(Document))}
            return [
                (c.document_id, names[c.document_id], c.text, c.embedding)
                for c in s.scalars(select(Chunk))
            ]

    def ask(self, question: str) -> AskOut:
        state = self._qa.invoke({"question": question})
        spec = state["spec"]
        return AskOut(
            question=question, intent=spec.intent, answer=state["answer"], spec=spec,
            columns=state.get("columns", []), rows=state.get("rows", [])[:50],
            citations=state.get("citations", []),
        )  # fmt: skip

    def _invoke(self, schema: type, prompt: tuple[str, str]) -> Any:
        chain = self._llm.with_structured_output(schema)
        return chain.invoke([SystemMessage(content=prompt[0]), HumanMessage(content=prompt[1])])

    # ------------------------------------------------------------ reports
    def monthly_report(self, month: str) -> MonthlyReport:
        df = self._frame()
        cur = df[df["month"] == month]
        if cur.empty:
            raise NotFoundError(f"No transactions in {month}.")
        prev_month = analytics.previous_month(month)
        prev = (
            analytics.compare(df, prev_month, month) if (df["month"] == prev_month).any() else None
        )
        by_cat = analytics.by_category(cur)
        anomalies_df = cur[cur["is_anomaly"]]
        with self._sf() as s:
            anomalies = [
                self._tx_out(t) for t in s.scalars(select(Transaction).where(Transaction.id.in_(anomalies_df["id"].tolist())))
            ] if len(anomalies_df) else []  # fmt: skip
        t = analytics.totals(cur)
        facts = {
            "month": month, "spend": t.spend, "income": t.income,
            "top_categories": [c.model_dump() for c in by_cat[:5]],
            "previous": prev_month if prev else None,
            "change": prev.change if prev else None, "change_pct": prev.change_pct if prev else None,
            "anomalies": len(anomalies),
        }  # fmt: skip
        narration: Narration = self._invoke(Narration, prompts.report(json.dumps(facts)))
        return MonthlyReport(
            month=month, totals=t, by_category=by_cat, top_merchants=analytics.top_merchants(cur, 8),
            previous=prev, anomalies=anomalies, narrative=narration.text,
        )  # fmt: skip

    # ------------------------------------------------------------ mappers
    @staticmethod
    def _doc_out(d: Document) -> DocumentOut:
        return DocumentOut(id=d.id, filename=d.filename, kind=d.kind, status=d.status,
                           n_transactions=d.n_transactions, n_duplicates=d.n_duplicates,
                           warnings=list(d.warnings or []), created_at=d.created_at)  # fmt: skip

    @staticmethod
    def _tx_out(t: Transaction) -> TransactionOut:
        return TransactionOut(id=t.id, document_id=t.document_id, date=t.date, description=t.description,
                              merchant=t.merchant, amount=t.amount, currency=t.currency, category=t.category,
                              category_source=t.category_source, is_anomaly=t.is_anomaly,
                              anomaly_reason=t.anomaly_reason)  # fmt: skip
