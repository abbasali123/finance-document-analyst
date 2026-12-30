"""LangGraph ingest workflow: [extract with LLM, unless CSV] -> categorize."""

from __future__ import annotations

from functools import partial
from typing import Any, TypedDict

from langchain_core.messages import HumanMessage, SystemMessage
from langgraph.graph import END, START, StateGraph

from finance_analyst import prompts
from finance_analyst.categories import categorize
from finance_analyst.parsing import Parsed
from finance_analyst.schemas import (
    CATEGORIES,
    CategoryBatch,
    ExtractedDocument,
    ExtractedTransaction,
)


class IngestState(TypedDict, total=False):
    filename: str
    parsed: Parsed
    doc_type: str
    txs: list[ExtractedTransaction]
    categories: list[str]
    sources: list[str]
    warnings: list[str]


def _ask(llm: Any, schema: type, prompt: tuple[str, str]) -> Any:
    chain = llm.with_structured_output(schema)
    return chain.invoke([SystemMessage(content=prompt[0]), HumanMessage(content=prompt[1])])


def route(state: IngestState) -> str:
    return "categorize" if state["parsed"].transactions is not None else "extract"


def extract(state: IngestState, llm: Any) -> dict:
    doc: ExtractedDocument = _ask(
        llm, ExtractedDocument, prompts.extract(state["parsed"].text, state["filename"])
    )
    warnings = list(state.get("warnings", []))
    if not doc.transactions:
        warnings.append("No transactions could be extracted from this document.")
    return {"txs": doc.transactions, "doc_type": doc.doc_type, "warnings": warnings}


def categorize_node(state: IngestState, llm: Any) -> dict:
    txs = state.get("txs") or state["parsed"].transactions or []
    cats: list[str] = [""] * len(txs)
    sources = ["rule"] * len(txs)
    unknown = []
    for i, t in enumerate(txs):
        c = categorize(t.description, t.amount)
        if c:
            cats[i] = c
        else:
            unknown.append(i)
    warnings = list(state.get("warnings", []))
    for start in range(0, len(unknown), 100):
        batch = unknown[start : start + 100]
        items = [(i, txs[i].description, txs[i].amount) for i in batch]
        try:
            out: CategoryBatch = _ask(llm, CategoryBatch, prompts.categorize(items))
            for a in out.assignments:
                if a.index in batch and a.category in CATEGORIES:
                    cats[a.index], sources[a.index] = a.category, "llm"
        except Exception as exc:  # categorisation is best-effort; never lose the transactions
            warnings.append(f"LLM categorisation failed ({type(exc).__name__}); used 'Other'.")
    cats = [c or "Other" for c in cats]
    return {"txs": txs, "categories": cats, "sources": sources, "warnings": warnings}


def build_ingest_graph(llm: Any):
    g = StateGraph(IngestState)
    g.add_node("extract", partial(extract, llm=llm))
    g.add_node("categorize", partial(categorize_node, llm=llm))
    g.add_conditional_edges(START, route, ["extract", "categorize"])
    g.add_edge("extract", "categorize")
    g.add_edge("categorize", END)
    return g.compile()
