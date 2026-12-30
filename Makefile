.PHONY: install test lint run web samples demo

install:
	uv venv --python 3.12 && uv pip install -e ".[dev]" && cd frontend && npm ci
test:
	.venv/bin/pytest -q && cd frontend && npm test
lint:
	.venv/bin/ruff check . && .venv/bin/ruff format --check . && cd frontend && npm run typecheck
run:
	.venv/bin/finance serve
web:
	cd frontend && npm run dev
samples:
	.venv/bin/finance import data/samples/*
demo:
	DEMO_MODE=true .venv/bin/finance import data/samples/* && DEMO_MODE=true .venv/bin/finance ask "What are my top merchants?"
