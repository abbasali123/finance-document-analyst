"""Read uploads (CSV / PDF / text) into raw text and, for CSV, transactions."""

from __future__ import annotations

import io
import re
from dataclasses import dataclass, field

import pandas as pd

from finance_analyst.errors import ValidationError
from finance_analyst.schemas import ExtractedTransaction

ALLOWED = {".csv", ".pdf", ".txt"}


@dataclass
class Parsed:
    ext: str
    text: str
    transactions: list[ExtractedTransaction] | None = None  # set for CSV only
    warnings: list[str] = field(default_factory=list)


def _find(cols: list[str], *needles: str) -> str | None:
    for n in needles:
        for c in cols:
            if n in c.lower():
                return c
    return None


def parse_csv(data: bytes) -> Parsed:
    try:
        df = pd.read_csv(io.BytesIO(data), dtype=str, skipinitialspace=True).dropna(how="all")
    except Exception as exc:
        raise ValidationError(f"Could not read CSV: {exc}") from None
    cols = list(df.columns)
    date_c = _find(cols, "date")
    desc_c = _find(cols, "description", "memo", "details", "payee", "merchant", "name")
    amt_c = _find(cols, "amount")
    debit_c, credit_c = _find(cols, "debit", "withdrawal"), _find(cols, "credit", "deposit")
    if not date_c or not desc_c or not (amt_c or debit_c or credit_c):
        raise ValidationError(
            f"CSV needs date, description and amount columns (found: {', '.join(cols)})."
        )

    def num(v) -> float:
        if v is None or (isinstance(v, float) and pd.isna(v)) or str(v).strip() == "":
            return 0.0
        s = str(v).strip()
        neg = s.startswith("(") and s.endswith(")")
        val = float(re.sub(r"[^0-9.\-]", "", s) or 0)
        return -abs(val) if neg else val

    txs, warnings = [], []
    for i, row in df.iterrows():
        d = pd.to_datetime(row[date_c], errors="coerce")
        desc = str(row[desc_c]).strip()
        if pd.isna(d) or not desc or desc == "nan":
            warnings.append(f"Row {int(i) + 2} skipped (bad date or description)")  # type: ignore[call-overload]
            continue
        if amt_c:
            amount = num(row[amt_c])
        else:
            amount = num(row[credit_c]) - abs(num(row[debit_c])) if credit_c or debit_c else 0.0
            if debit_c and not credit_c:
                amount = -abs(num(row[debit_c]))
        txs.append(ExtractedTransaction(date=d.date(), description=desc, amount=amount))
    text = df.to_csv(index=False)
    return Parsed(".csv", text, txs, warnings[:20])


def parse_pdf(data: bytes) -> Parsed:
    from pypdf import PdfReader

    try:
        reader = PdfReader(io.BytesIO(data))
        text = "\n".join((p.extract_text() or "") for p in reader.pages)
    except Exception as exc:
        raise ValidationError(f"Could not read PDF: {exc}") from None
    if not text.strip():
        raise ValidationError("The PDF has no extractable text (scanned images are not supported).")
    return Parsed(".pdf", text)


def parse_upload(filename: str, data: bytes, max_mb: int) -> Parsed:
    if len(data) > max_mb * 1024 * 1024:
        raise ValidationError(f"File is larger than {max_mb} MB.")
    if not data:
        raise ValidationError("File is empty.")
    ext = "." + filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    if ext not in ALLOWED:
        raise ValidationError(f"Unsupported file type '{ext}'. Upload CSV, PDF or TXT.")
    if ext == ".csv":
        return parse_csv(data)
    if ext == ".pdf":
        return parse_pdf(data)
    text = data.decode("utf-8", errors="replace")
    if not text.strip():
        raise ValidationError("File is empty.")
    return Parsed(".txt", text)
