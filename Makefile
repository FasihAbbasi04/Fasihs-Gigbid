.PHONY: install dev api web test e2e eval smoke-eval lint seed demo crash-demo mcp-portfolio mcp-inspector

PY ?= python

install:
	$(PY) -m pip install -e ".[dev]"
	cd apps/web && npm install

# API + built web app on http://127.0.0.1:8000
dev: web
	uvicorn apps.api.main:app --reload --host 127.0.0.1 --port 8000

api:
	uvicorn apps.api.main:app --reload --port 8000

web:
	cd apps/web && npm run gen:api && npm run build

test:
	pytest -q

e2e:
	$(PY) tools/run_e2e.py

eval:
	$(PY) -m evals.runners.run_all

smoke-eval:
	$(PY) -m evals.runners.run_all --smoke

lint:
	ruff check .
	cd apps/web && npm run typecheck

# Run one scouting pass for every user (starts bid threads for new bid-worthy jobs)
seed:
	$(PY) -m worker.scout --once --force

demo: seed dev

# Viva C6: pause at approval, kill the API process, restart, approve exactly once
crash-demo:
	$(PY) tools/crash_resume_demo.py

mcp-portfolio:
	$(PY) -m mcp_servers.portfolio.server

mcp-inspector:
	npx @modelcontextprotocol/inspector $(PY) -m mcp_servers.portfolio.server
