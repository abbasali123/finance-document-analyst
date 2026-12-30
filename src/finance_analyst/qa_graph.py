"""LangGraph question-answering workflow with one self-correction step.

  plan -> (document?) retrieve -> answer_docs -> END
       -> execute -> (no rows and first try?) replan -> execute -> narrate -> END

The model only produces a structured QuerySpec and prose; every number comes from pandas.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from functools import partial
from typing import Any, TypedDict

import pandas as pd
from langchain_core.messages import HumanMessage, SystemMessage
from langgraph.graph import END, START, StateGraph

from finance_analyst import analytics, prompts
from finance_analyst.embeddings import cosine_top_k
from finance_analyst.schemas import CATEGORIES, Citation, Narration, QuerySpec

ChunkRow = tuple[int, str, str, list[float]]  # document_id, filename, text, embedding


class QAState(TypedDict, total=False):
    question: str
    spec: QuerySpec
    attempts: int
    columns: list[str]
    rows: list[list]
    answer: str
    citations: list[Citation]


class QADeps(TypedDict):
    llm: Any
    embedder: Any
    frame: Callable[[], pd.DataFrame]
    chunks: Callable[[], list[ChunkRow]]


def _ask(llm: Any, schema: type, prompt: tuple[str, str]) -> Any:
    return llm.with_structured_output(schema).invoke(
        [SystemMessage(content=prompt[0]), HumanMessage(content=prompt[1])]
    )


def sanitize(spec: QuerySpec) -> QuerySpec:
    """Never trust model output: unknown categories are dropped, reversed dates fixed."""
    if spec.category:
        spec.category = next((c for c in CATEGORIES if c.lower() == spec.category.lower()), None)
    if spec.date_from and spec.date_to and spec.date_from > spec.date_to:
        spec.date_from, spec.date_to = spec.date_to, spec.date_from
    return spec


def _plan_prompt(state: QAState, d: QADeps, hint: str = "") -> tuple[str, str]:
    df = d["frame"]()
    first = df["date"].min().date() if len(df) else None
    last = df["date"].max().date() if len(df) else None
    merchants = df["merchant"].value_counts().head(40).index.tolist() if len(df) else []
    return prompts.plan_query(state["question"], first, last, merchants, hint)


def plan(state: QAState, d: QADeps) -> dict:
    spec = sanitize(_ask(d["llm"], QuerySpec, _plan_prompt(state, d)))
    return {"spec": spec, "attempts": 0}


def replan(state: QAState, d: QADeps) -> dict:
    hint = state["spec"].model_dump_json(exclude_none=True)
    spec = sanitize(_ask(d["llm"], QuerySpec, _plan_prompt(state, d, hint)))
    return {"spec": spec, "attempts": state.get("attempts", 0) + 1}


def execute(state: QAState, d: QADeps) -> dict:
    cols, rows, _ = analytics.run_query(d["frame"](), state["spec"])
    return {"columns": cols, "rows": rows}


def _empty(state: QAState) -> bool:
    cols, rows = state["columns"], state["rows"]
    if len(cols) == 1 and cols[0] in ("count", "total_spend", "total_income", "net", "average"):
        return rows[0][0] == 0
    return not rows


def after_plan(state: QAState) -> str:
    return "retrieve" if state["spec"].intent == "document" else "execute"


def after_execute(state: QAState) -> str:
    return "replan" if _empty(state) and state.get("attempts", 0) < 1 else "narrate"


def narrate(state: QAState, d: QADeps) -> dict:
    result = json.dumps({"columns": state["columns"], "rows": state["rows"]}, default=str)
    out: Narration = _ask(
        d["llm"], Narration,
        prompts.answer(state["question"], state["spec"].model_dump_json(exclude_none=True), result),
    )  # fmt: skip
    return {"answer": out.text}


def retrieve_and_answer(state: QAState, d: QADeps) -> dict:
    chunks = d["chunks"]()
    if not chunks:
        return {"answer": "No documents have been uploaded yet.", "citations": []}
    qv = d["embedder"].embed_query(state["question"])
    top = cosine_top_k(qv, [c[3] for c in chunks], 3)
    picked = [(chunks[i], score) for i, score in top]
    out: Narration = _ask(
        d["llm"],
        Narration,
        prompts.doc_answer(state["question"], [(c[1], c[2]) for c, _ in picked]),
    )
    cites = [
        Citation(
            document_id=c[0], filename=c[1], snippet=" ".join(c[2].split())[:240], score=round(s, 3)
        )
        for c, s in picked
    ]
    return {"answer": out.text, "citations": cites}


def build_qa_graph(deps: QADeps):
    g = StateGraph(QAState)
    g.add_node("plan", partial(plan, d=deps))
    g.add_node("execute", partial(execute, d=deps))
    g.add_node("replan", partial(replan, d=deps))
    g.add_node("narrate", partial(narrate, d=deps))
    g.add_node("retrieve", partial(retrieve_and_answer, d=deps))
    g.add_edge(START, "plan")
    g.add_conditional_edges("plan", after_plan, ["retrieve", "execute"])
    g.add_conditional_edges("execute", after_execute, ["replan", "narrate"])
    g.add_edge("replan", "execute")
    g.add_edge("narrate", END)
    g.add_edge("retrieve", END)
    return g.compile()
