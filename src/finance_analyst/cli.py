"""CLI: `finance serve | import FILE... | ask QUESTION | report MONTH | check`."""

from __future__ import annotations

import argparse
from pathlib import Path

from finance_analyst.config import get_settings


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="finance", description="Personal finance document analyst")
    sub = p.add_subparsers(dest="cmd", required=True)
    sv = sub.add_parser("serve")
    sv.add_argument("--host", default="127.0.0.1")
    sv.add_argument("--port", type=int, default=8000)
    im = sub.add_parser("import", help="import statements / invoices")
    im.add_argument("files", nargs="+")
    a = sub.add_parser("ask")
    a.add_argument("question")
    r = sub.add_parser("report")
    r.add_argument("month", help="YYYY-MM")
    sub.add_parser("check")
    args = p.parse_args(argv)

    if args.cmd == "serve":
        import uvicorn

        uvicorn.run(
            "finance_analyst.api.app:app_factory", factory=True, host=args.host, port=args.port
        )
        return 0
    if args.cmd == "check":
        s = get_settings()
        print(f"model: {s.llm_provider}:{s.llm_model}  demo: {s.demo_mode}")
        missing = s.missing_credentials()
        print("missing: " + ", ".join(missing) if missing else "configuration OK")
        return 1 if missing else 0

    from finance_analyst.api.app import report_markdown
    from finance_analyst.factory import build_service

    svc = build_service()
    if args.cmd == "import":
        for f in args.files:
            doc = svc.ingest(Path(f).name, Path(f).read_bytes())
            print(
                f"{doc.filename}: {doc.n_transactions} transactions ({doc.n_duplicates} duplicates)"
            )
    elif args.cmd == "ask":
        out = svc.ask(args.question)
        print(out.answer)
    elif args.cmd == "report":
        print(report_markdown(svc.monthly_report(args.month)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
