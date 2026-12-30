from datetime import date

import pytest

from finance_analyst.errors import NotFoundError, ValidationError
from finance_analyst.qa_graph import build_qa_graph, sanitize
from finance_analyst.schemas import QuerySpec


def test_ingest_samples(loaded):
    docs = {d.filename: d for d in loaded.list_documents()}
    assert docs["checking_2025-03.csv"].n_transactions == 36
    assert docs["invoice_brightside_dental.txt"].kind == "invoice"
    assert loaded.summary().totals.count == 107


def test_reimport_is_idempotent_but_keeps_real_duplicate_charges(svc):
    csv = b"Date,Description,Amount\n2025-01-02,STARBUCKS #1,-5.00\n2025-01-02,STARBUCKS #1,-5.00\n"
    assert svc.ingest("a.csv", csv).n_transactions == 2  # two genuine identical charges kept
    again = svc.ingest("a-again.csv", csv)
    assert again.n_transactions == 0 and again.n_duplicates == 2


def test_anomalies_found_in_samples(loaded):
    flagged = {t.description for t in loaded.list_transactions(anomalies_only=True).items}
    assert "LUXURY WATCH BOUTIQUE" in flagged
    assert "STARBUCKS #8821" in flagged  # the planted duplicate charge


def test_delete_document_removes_transactions(loaded):
    doc = next(d for d in loaded.list_documents() if d.filename.endswith("01.csv"))
    before = loaded.summary().totals.count
    loaded.delete_document(doc.id)
    assert loaded.summary().totals.count == before - doc.n_transactions
    with pytest.raises(NotFoundError):
        loaded.delete_document(doc.id)


def test_user_category_override(loaded):
    tx = loaded.list_transactions(q="LUXURY").items[0]
    out = loaded.set_category(tx.id, "Entertainment")
    assert out.category == "Entertainment" and out.category_source == "user"
    with pytest.raises(ValidationError):
        loaded.set_category(tx.id, "Nonsense")


def test_ask_analytics_numbers_come_from_data(loaded):
    a = loaded.ask("How much did I spend in March?")
    march = loaded.summary(date_from=date(2025, 3, 1)).totals.spend
    assert a.rows == [[march]] and f"${march:,.2f}" in a.answer
    assert loaded.ask("What are my top merchants?").rows[0][0] == "Oakwood Property"


def test_ask_documents_cites_source(loaded):
    a = loaded.ask("What does the dental invoice say about payment terms?")
    assert a.intent == "document" and a.citations[0].filename == "invoice_brightside_dental.txt"
    assert "Net 30" in a.answer


def test_ask_with_no_data(svc):
    assert "$0.00" in svc.ask("How much did I spend?").answer
    assert "No documents" in svc.ask("What does the invoice say about terms?").answer


def test_empty_result_triggers_one_replan(loaded):
    """The graph re-plans once when a query matches nothing, then stops."""
    calls = []
    real = loaded._llm

    class Stub:
        def with_structured_output(self, schema):
            inner = real.with_structured_output(schema)

            class W:
                def invoke(self, messages, *a, **k):
                    if schema is QuerySpec:
                        calls.append(messages[-1].content)
                        if len(calls) == 1:
                            return QuerySpec(metric="count", merchant="no-such-merchant")
                        return QuerySpec(metric="count")
                    return inner.invoke(messages, *a, **k)

            return W()

    loaded._qa = build_qa_graph(
        {"llm": Stub(), "embedder": loaded._embedder, "frame": loaded._frame,
         "chunks": loaded._chunk_rows}
    )  # fmt: skip
    out = loaded.ask("anything")
    assert len(calls) == 2 and "previous query matched no transactions" in calls[1]
    assert out.rows == [[107]]


def test_monthly_report(loaded):
    r = loaded.monthly_report("2025-03")
    assert r.previous and r.previous.a == "2025-02"
    assert any("LUXURY" in t.description for t in r.anomalies)
    assert "2025-03" in r.narrative
    with pytest.raises(NotFoundError):
        loaded.monthly_report("2030-01")


def test_model_output_is_sanitized():
    assert sanitize(QuerySpec(category="not-a-category")).category is None
    assert sanitize(QuerySpec(category="dining")).category == "Dining"
