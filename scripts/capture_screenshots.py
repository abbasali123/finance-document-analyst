"""Capture README screenshots of the React app.

    export DEMO_MODE=true DATABASE_URL=sqlite:////tmp/finance-shots.db
    finance import data/samples/*          # seed
    finance serve &                        # API on :8000
    (cd frontend && npm run dev &)         # UI on :5173
    python scripts/capture_screenshots.py [http://localhost:5173]

Playwright is deliberately not a project dependency: install it somewhere else.
"""

from __future__ import annotations

import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://localhost:5173"
OUT = Path(__file__).resolve().parent.parent / "docs" / "screenshots"
OUT.mkdir(parents=True, exist_ok=True)
QUESTIONS = [
    "How much did I spend on dining in February?",
    "What are my top merchants?",
    "What does the dental invoice say about payment terms?",
]


def main() -> None:
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="chrome")
        page = browser.new_page(viewport={"width": 1280, "height": 900}, device_scale_factor=2)

        def shot(name: str, full: bool = False) -> None:
            page.wait_for_timeout(600)
            page.screenshot(path=str(OUT / f"{name}.png"), full_page=full)
            print("saved", name)

        page.goto(f"{BASE}/#/")
        page.wait_for_selector(".kpis")

        def go(route: str) -> None:
            page.evaluate(f"location.hash = '#/{route}'")

        shot("01-overview", full=True)

        go("transactions")
        page.get_by_label("Unusual only").check()
        page.wait_for_selector("tr.flagged")
        shot("02-unusual-transactions")

        go("ask")
        for q in QUESTIONS:
            page.get_by_label("Question").fill(q)
            page.get_by_role("button", name="Ask").click()
            page.wait_for_function(
                "n => document.querySelectorAll('.bubble.bot').length >= n && "
                "!document.body.innerText.includes('Thinking')",
                arg=QUESTIONS.index(q) + 1,
            )
        shot("03-ask", full=True)

        go("reports")
        page.get_by_label("Month").select_option("2025-03")
        page.wait_for_selector(".lead")
        shot("04-monthly-report", full=True)

        go("upload")
        page.wait_for_selector("table.tx tbody tr")
        shot("05-documents")
        browser.close()


if __name__ == "__main__":
    main()
