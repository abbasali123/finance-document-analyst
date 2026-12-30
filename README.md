# Finance Document Analyst

Upload bank statements, invoices and receipts. The app **extracts the transactions, categorizes them, flags unusual ones, answers questions in plain English and writes monthly reports**, with charts that make trends easy to see.

Built with **LangChain, LangGraph, Pandas, PostgreSQL, FastAPI** and a **React + Vite + TypeScript** frontend.

![Overview](docs/screenshots/01-overview.png)

## What it does

| | |
|---|---|
| **Structured extraction** | CSV exports are parsed directly. PDF/text statements and invoices go through an LLM that returns a Pydantic `ExtractedDocument` (date, description, signed amount, document type). |
| **Categorization** | Keyword rules first (free, deterministic); the LLM only sees what rules miss. You can override any category and the override sticks. |
| **Unusual transactions** | Three transparent rules over your own history: category outliers (median + scaled MAD), duplicate charges, large first-time merchants. Each flag explains *why*. |
| **Ask in natural language** | A LangGraph workflow turns the question into a validated `QuerySpec` (never SQL or code), runs it in pandas, and narrates the result. If a query matches nothing it re-plans once. Questions about a document's content use RAG with citations. |
| **Reports and comparison** | Monthly report (totals, categories, merchants, change vs previous month, anomalies, narrative), downloadable as Markdown. |
| **Visualisation** | Income vs spending trend, category breakdown, month-over-month deltas. |

**Numbers never come from the model.** The LLM plans the query and writes the sentence; every figure is computed by pandas from your transactions. Model output is validated (unknown categories dropped, dates fixed) before use.

| Unusual transactions | Ask |
|---|---|
| ![Unusual](docs/screenshots/02-unusual-transactions.png) | ![Ask](docs/screenshots/03-ask.png) |

More: [monthly report](docs/screenshots/04-monthly-report.png), [documents](docs/screenshots/05-documents.png).

## Architecture

```mermaid
flowchart LR
    UI[React UI] -->|/api| API[FastAPI]
    API --> S[FinanceService]
    S --> IG[[Ingest graph]]
    S --> QA[[Q&A graph]]
    IG --> P{CSV?}
    P -- yes --> C[Categorize: rules, then LLM]
    P -- no --> E[LLM structured extraction] --> C
    C --> DB[(PostgreSQL / SQLite)]
    S --> AN[Pandas analytics<br/>summaries, compare, anomalies]
    AN --> DB
    QA --> PL[Plan QuerySpec] --> EX[Execute in pandas] --> N[Narrate]
    EX -- no rows, first try --> PL
    QA --> R[Retrieve chunks, answer with citations]
```

Sign convention: expenses are **negative**, income positive. "Spend" excludes transfers. Re-importing a file is idempotent (per-transaction fingerprints), while genuine identical charges on the same day are kept.

## Quick start

```bash
cp .env.example .env         # add OPENAI_API_KEY (or GOOGLE_API_KEY + LLM_PROVIDER=google_genai)
make install                 # Python 3.12 venv + npm ci
make run                     # API on :8000
make web                     # UI on http://localhost:5173
make samples                 # optional: import data/samples (3 months of statements + an invoice)
```

No API key yet? Set `DEMO_MODE=true` for a deterministic offline model so the whole app (extraction, categorization, Q&A, reports) runs end to end. It is a stand-in for the language steps only.

CLI: `finance import FILE…`, `finance ask "top merchants?"`, `finance report 2025-03`.

### Docker

```bash
cp .env.example .env && docker compose up --build
# UI http://localhost:8080 · API http://localhost:8000/docs
```

Compose runs PostgreSQL, a one-shot Alembic migration, the API and the nginx-served UI.

## Configuration

See [.env.example](.env.example): `LLM_PROVIDER`, `LLM_MODEL`, `OPENAI_API_KEY` / `GOOGLE_API_KEY`, `DATABASE_URL`, `MAX_UPLOAD_MB`, `ANOMALY_MAD_THRESHOLD`, `ANOMALY_MIN_AMOUNT`, `API_KEY` (optional `X-API-Key` auth), `LANGSMITH_*` for tracing.

## API

`POST /api/documents` (multipart) · `GET|DELETE /api/documents` · `GET /api/transactions?month=&category=&q=&anomalies=` · `PATCH /api/transactions/{id}` · `GET /api/summary` · `GET /api/compare?a=&b=` · `POST /api/ask` · `GET /api/reports/monthly?month=` (`.md` for Markdown). Docs at `/docs`.

## Privacy and safety

- Your documents and transactions stay in your own database. With a hosted model, document text (for PDF/TXT extraction), uncategorized descriptions and your questions are sent to that provider; CSV statements are never sent in full.
- Uploads are limited by type and size; statements are parsed as data. Document text, questions and snippets are passed to the model as tagged data, not instructions.
- Optional API key; `/health` is open.
- This is an analysis aid, not financial advice. Scanned (image-only) PDFs are not supported.

## Development

```bash
make test    # pytest (31 tests) + vitest
make lint
python scripts/make_samples.py          # regenerate sample data
python scripts/capture_screenshots.py   # needs playwright installed separately
```

## License

MIT
