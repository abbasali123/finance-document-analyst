from fastapi.testclient import TestClient

from finance_analyst.api.app import create_app
from finance_analyst.config import Settings
from finance_analyst.factory import build_service

from .conftest import SAMPLES


def test_upload_and_browse(client):
    f = SAMPLES / "checking_2025-01.csv"
    r = client.post("/api/documents", files={"file": (f.name, f.read_bytes(), "text/csv")})
    assert r.status_code == 201 and r.json()["n_transactions"] == 34
    page = client.get("/api/transactions", params={"month": "2025-01", "category": "Dining"}).json()
    assert page["total"] > 0 and all(t["category"] == "Dining" for t in page["items"])
    assert client.get("/api/summary").json()["totals"]["count"] == 34
    assert len(client.get("/api/documents").json()) == 1


def test_validation_errors(client):
    bad = client.post("/api/documents", files={"file": ("x.exe", b"1", "application/x")})
    assert bad.status_code == 422
    assert client.get("/api/transactions", params={"month": "March"}).status_code == 422
    assert client.get("/api/reports/monthly", params={"month": "2031-01"}).status_code == 404
    assert client.post("/api/ask", json={"question": "x"}).status_code == 422
    assert client.patch("/api/transactions/999", json={"category": "Dining"}).status_code == 404
    assert client.delete("/api/documents/999").status_code == 404


def test_ask_report_compare(loaded_client):
    c = loaded_client
    a = c.post("/api/ask", json={"question": "How much did I spend on dining in February?"}).json()
    assert a["intent"] == "analytics" and a["rows"][0][0] > 0
    cmp = c.get("/api/compare", params={"a": "2025-02", "b": "2025-03"}).json()
    assert cmp["change"] > 0
    md = c.get("/api/reports/monthly.md", params={"month": "2025-03"})
    assert md.text.startswith("# Spending report: 2025-03") and "Unusual transactions" in md.text
    patched = c.patch("/api/transactions/1", json={"category": "Health"}).json()
    assert patched["category"] == "Health"


def test_api_key(settings):
    s = Settings(**{**settings.model_dump(), "api_key": "k"})
    with TestClient(create_app(s, build_service(s))) as c:
        assert c.get("/health").status_code == 200
        assert c.get("/api/summary").status_code == 401
        assert c.get("/api/summary", headers={"X-API-Key": "k"}).status_code == 200
