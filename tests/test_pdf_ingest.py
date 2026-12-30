from finance_analyst.parsing import parse_upload


def make_pdf(lines: list[str]) -> bytes:
    """Smallest valid single-page PDF with the given text lines."""
    stream = "BT /F1 11 Tf 40 780 Td 14 TL " + " ".join(f"({ln}) Tj T*" for ln in lines) + " ET"
    objs = [
        "<< /Type /Catalog /Pages 2 0 R >>",
        "<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 800] /Contents 4 0 R "
        "/Resources << /Font << /F1 5 0 R >> >> >>",
        f"<< /Length {len(stream)} >>\nstream\n{stream}\nendstream",
        "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    out, offsets = b"%PDF-1.4\n", []
    for i, o in enumerate(objs, 1):
        offsets.append(len(out))
        out += f"{i} 0 obj\n{o}\nendobj\n".encode()
    xref = len(out)
    out += f"xref\n0 {len(objs) + 1}\n0000000000 65535 f \n".encode()
    out += "".join(f"{o:010d} 00000 n \n" for o in offsets).encode()
    out += f"trailer\n<< /Size {len(objs) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF".encode()
    return out


def test_pdf_text_is_extracted():
    pdf = make_pdf(["2025-04-02 STARBUCKS #1 -5.40", "2025-04-03 PAYROLL 2000.00"])
    parsed = parse_upload("s.pdf", pdf, 10)
    assert "STARBUCKS" in parsed.text and parsed.transactions is None


def test_pdf_statement_goes_through_llm_extraction(svc):
    pdf = make_pdf(["2025-04-02 STARBUCKS #1 -5.40", "2025-04-03 ACME PAYROLL 2000.00"])
    doc = svc.ingest("april.pdf", pdf)
    assert doc.n_transactions == 2
    items = svc.list_transactions().items
    assert {t.category for t in items} == {"Dining", "Income"}
