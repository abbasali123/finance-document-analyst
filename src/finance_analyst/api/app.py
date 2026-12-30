"""FastAPI app. Everything is under /api (nginx / Vite proxy)."""

from __future__ import annotations

import hmac
import re
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import date

from fastapi import (
    APIRouter,
    Depends,
    FastAPI,
    File,
    Header,
    HTTPException,
    Query,
    Request,
    UploadFile,
)
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, PlainTextResponse

from finance_analyst import __version__
from finance_analyst.config import Settings, get_settings
from finance_analyst.errors import ConflictError, FinanceError, NotFoundError, ValidationError
from finance_analyst.factory import build_service
from finance_analyst.schemas import (
    CATEGORIES,
    AskIn,
    AskOut,
    CategoryPatch,
    Comparison,
    DocumentOut,
    MonthlyReport,
    Summary,
    TransactionOut,
    TransactionPage,
)
from finance_analyst.service import FinanceService

MONTH = re.compile(r"^\d{4}-(0[1-9]|1[0-2])$")


def _month(value: str) -> str:
    if not MONTH.match(value):
        raise ValidationError("Month must look like 2025-03.")
    return value


def report_markdown(r: MonthlyReport) -> str:
    lines = [f"# Spending report: {r.month}", "", r.narrative, "", "## Totals",
             f"- Spend: ${r.totals.spend:,.2f}", f"- Income: ${r.totals.income:,.2f}",
             f"- Net: ${r.totals.net:,.2f}", "", "## By category"]  # fmt: skip
    lines += [f"- {c.category}: ${c.spend:,.2f} ({c.share:.0%})" for c in r.by_category]
    lines += ["", "## Top merchants"] + [
        f"- {m.merchant}: ${m.spend:,.2f} ({m.count}x)" for m in r.top_merchants
    ]
    if r.previous:
        lines += [
            "",
            f"## Versus {r.previous.a}",
            f"- Change: ${r.previous.change:,.2f} ({r.previous.change_pct}%)",
        ]
    if r.anomalies:
        lines += ["", "## Unusual transactions"]
        lines += [
            f"- {t.date} {t.description} ${abs(t.amount):,.2f}: {t.anomaly_reason}"
            for t in r.anomalies
        ]
    return "\n".join(lines) + "\n"


def create_app(settings: Settings | None = None, service: FinanceService | None = None) -> FastAPI:
    settings = settings or get_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        app.state.service = service or build_service(settings)
        yield

    app = FastAPI(title="Finance Document Analyst", version=__version__, lifespan=lifespan)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[o.strip() for o in settings.cors_origins.split(",") if o.strip()],
        allow_methods=["GET", "POST", "PATCH", "DELETE"],
        allow_headers=["X-API-Key", "Content-Type"],
    )

    @app.exception_handler(FinanceError)
    async def _err(_: Request, exc: FinanceError) -> JSONResponse:
        code = {NotFoundError: 404, ConflictError: 409, ValidationError: 422}.get(type(exc), 400)
        return JSONResponse({"detail": str(exc)}, status_code=code)

    def svc(request: Request) -> FinanceService:
        return request.app.state.service

    def auth(x_api_key: str | None = Header(default=None)) -> None:
        if settings.api_key is None:
            return
        if not x_api_key or not hmac.compare_digest(x_api_key, settings.api_key.get_secret_value()):
            raise HTTPException(401, "Invalid or missing API key")

    @app.get("/health")
    @app.get("/api/health")
    def health() -> dict:
        return {"status": "ok", "version": __version__}

    api = APIRouter(prefix="/api", dependencies=[Depends(auth)])

    @api.get("/config")
    def config() -> dict:
        return {"categories": CATEGORIES, "currency": settings.currency,
                "auth_required": settings.api_key is not None,
                "max_upload_mb": settings.max_upload_mb}  # fmt: skip

    @api.post("/documents", response_model=DocumentOut, status_code=201)
    async def upload(file: UploadFile = File(...), s: FinanceService = Depends(svc)) -> DocumentOut:
        data = await file.read(settings.max_upload_mb * 1024 * 1024 + 1)
        return s.ingest(file.filename or "upload", data)

    @api.get("/documents", response_model=list[DocumentOut])
    def documents(s: FinanceService = Depends(svc)):
        return s.list_documents()

    @api.delete("/documents/{doc_id}", status_code=204)
    def delete_document(doc_id: int, s: FinanceService = Depends(svc)) -> None:
        s.delete_document(doc_id)

    @api.get("/transactions", response_model=TransactionPage)
    def transactions(
        month: str | None = None, category: str | None = None, q: str | None = None,
        anomalies: bool = False, limit: int = Query(100, ge=1, le=500), offset: int = Query(0, ge=0),
        s: FinanceService = Depends(svc),
    ):  # fmt: skip
        return s.list_transactions(
            _month(month) if month else None, category, q, anomalies, limit, offset
        )

    @api.patch("/transactions/{tx_id}", response_model=TransactionOut)
    def patch_tx(tx_id: int, body: CategoryPatch, s: FinanceService = Depends(svc)):
        return s.set_category(tx_id, body.category)

    @api.get("/summary", response_model=Summary)
    def summary(
        date_from: date | None = None, date_to: date | None = None, s: FinanceService = Depends(svc)
    ):
        return s.summary(date_from, date_to)

    @api.get("/compare", response_model=Comparison)
    def compare(a: str, b: str, s: FinanceService = Depends(svc)):
        return s.compare(_month(a), _month(b))

    @api.post("/ask", response_model=AskOut)
    def ask(body: AskIn, s: FinanceService = Depends(svc)):
        return s.ask(body.question)

    @api.get("/reports/monthly", response_model=MonthlyReport)
    def report(month: str, s: FinanceService = Depends(svc)):
        return s.monthly_report(_month(month))

    @api.get("/reports/monthly.md", response_class=PlainTextResponse)
    def report_md(month: str, s: FinanceService = Depends(svc)) -> PlainTextResponse:
        return PlainTextResponse(
            report_markdown(s.monthly_report(_month(month))), media_type="text/markdown"
        )

    app.include_router(api)
    return app


def app_factory() -> FastAPI:
    return create_app()
