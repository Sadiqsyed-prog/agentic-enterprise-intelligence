---
name: agentic-enterprise-intelligence
description: Stand up, customize, audit, and run the Agentic Enterprise Intelligence System — a full-stack Hybrid RAG (pgvector/numpy + BM25 + RRF), AST-gated safe NL-to-SQL, LangGraph orchestration, RBAC, and PDF/CSV reporting platform with zero-fabrication citations. Use when building or deploying an enterprise document-and-SQL Q&A app, configuring local Ollama/Gemini/OpenAI-compatible LLMs, adding guarded NL-to-SQL analytics, or running the 14-case RAG/SQL evaluation harness.
compatibility: Requires Python 3.10+ (3.12 recommended) and Node.js 18+ (22 recommended). Docker Compose is optional for PostgreSQL 16 + pgvector. Runs out of the box offline on SQLite with zero paid API keys.
metadata:
  version: "1.0.0"
  author: "Syed Mohammed Sadiq"
  category: "ai-engineering"
  tags:
    - rag
    - hybrid-search
    - langgraph
    - nl-to-sql
    - fastapi
    - react
    - enterprise-ai
    - pgvector
---

# Agentic Enterprise Intelligence System

You have a complete, production-structured full-stack enterprise knowledge and analytics platform (`FastAPI` + `LangGraph` + `React 19` + `TypeScript` + `PostgreSQL 16 / pgvector` or `SQLite`).

## When to Use This Skill
Activate this workflow whenever the user wants to:
- Stand up a secure enterprise Q&A and BI analytics app over business documents (`PDF`, `DOCX`, `TXT`, `MD`, `CSV`, `XLSX`) and structured SQL tables.
- Implement or extend **Hybrid RAG** (dense cosine vector + `rank-bm25` + weighted RRF + reranking) with chunk-level provenance citations (`[C1..Ck]`).
- Add or audit **safe read-only NL-to-SQL** protected by a `sqlglot` AST allowlist gate (`[SQL1]`).
- Configure **LangGraph `StateGraph`** orchestration with inspectable execution traces and deterministic citation verification.
- Switch LLM providers cleanly between `deterministic_offline`, Google `gemini`, `openai_compatible`, and local `local_ollama` (e.g., `qwen3.5:4b`).
- Deploy via Docker Compose (`pgvector`) or a single-container `railway.Dockerfile`, or verify quality via the 14-case benchmark harness.

## Package Structure
- `01_source/backend/` — Modular FastAPI REST v1 app (`core`, `db`, `auth`, `ingestion`, `retrieval`, `analytics`, `agents`, `reports`, `evaluation`, `admin`, `api`).
- `01_source/frontend/` — React 19 + TypeScript + Vite + Tailwind + Recharts workspace (`Porcelain Cobalt` Glassmorphism + Neumorphism UI, `/overview`, `/analytics`, `/knowledge`, `/intelligence`, `/quality`, `/governance`).
- `01_source/migrations/` — Alembic migrations (`alembic.ini` sets `script_location = .`, so always run Alembic from `01_source/migrations/`).
- `02_tests/` — 28 Pytest backend tests, 4 Vitest frontend tests, and `02_tests/evaluation/run_eval.py` (14-case RAG/SQL/citation benchmark).
- `03_deploy/` — Dockerfiles (`backend.Dockerfile`, `frontend.Dockerfile`, `railway.Dockerfile`), Nginx config, PowerShell scripts (`setup.ps1`, `dev_backend.ps1`, `dev_frontend.ps1`, `run_checks.ps1`, `reset_demo.ps1`), `verify_live_e2e.py`, and `ci/ci.yml`.
- `_shared/` — Binding policy docs (`citation_contract.md`, `sql_allowlist_policy.md`).
- `_reference/` — Architecture diagrams, API docs, safe NL-to-SQL guide, walkthrough, troubleshooting, and synthetic sample corpus.
- `.env.example`, `docker-compose.yml`, `railway.toml`, `_router.md`, `README.md`.

## Mandatory Operating & Security Contracts
Always follow these rules when running, editing, or extending the codebase:
1. **Deterministic Guardrails Over LLM Trust**: Keep document parsing, BM25/vector search, RRF fusion (`0.55` vector / `0.45` BM25, `k=60`), `sqlglot` AST SQL validation, read-only SQL execution, RBAC, and citation verification strictly deterministic in Python.
2. **Citation Grounding Contract** (see `_shared/citation_contract.md`): Keep every answer separated into **Retrieved Evidence** (`[C1..Ck]` / `[SQL1]`), **Analytical Inference**, and **Evidence Gaps / Limitations**. Never invent or bypass `[C*]` / `[SQL*]` tags.
3. **Safe NL-to-SQL Policy** (see `_shared/sql_allowlist_policy.md`):
   - Single `SELECT` statement only (no DDL/DML, comments, multi-statements, or `SELECT *`; `COUNT(*)` allowed).
   - Strictly allowlisted tables (`departments`, `products`, `customers`, `sales_orders`, `support_tickets`) and columns.
   - Blocked dangerous functions (`pg_sleep`, `lo_import`, `dblink`, etc.).
   - Hard caps: `LIMIT <= 100`, `3000 ms` timeout, and least-privilege read-only execution (`aei_readonly` on PostgreSQL, `mode=ro` URI + `PRAGMA query_only=ON` on SQLite).
4. **Secrets & Production Hygiene**:
   - Never commit `.env`, API keys, JWT secrets, or runtime `*.db` / `storage/` files.
   - Before loading real company data, copy `.env.example` to `.env`, set `SEED_DEMO_DATA=false`, and generate a fresh random `JWT_SECRET_KEY`.
5. **Alembic Working Directory**: Always execute `alembic upgrade head` from `01_source/migrations/` (because `alembic.ini` uses `script_location = .`).

## Quick-Start Workflows

### Option A — Local Zero-Docker (SQLite + Offline Mode)
On Windows PowerShell:
```powershell
powershell -ExecutionPolicy Bypass -File .\03_deploy\scripts\setup.ps1
# Terminal 1 (http://127.0.0.1:8000 | Swagger: /docs)
powershell -ExecutionPolicy Bypass -File .\03_deploy\scripts\dev_backend.ps1
# Terminal 2 (http://localhost:5173)
powershell -ExecutionPolicy Bypass -File .\03_deploy\scripts\dev_frontend.ps1
```
On Linux/macOS:
```bash
cp .env.example .env
python3 -m venv 01_source/backend/.venv
source 01_source/backend/.venv/bin/activate
pip install -r 01_source/backend/requirements.txt
(cd 01_source/migrations && alembic upgrade head)
(cd 01_source/backend && uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload)
# In a second terminal:
cd 01_source/frontend && npm ci && npm run dev
```

### Option B — Docker Compose (PostgreSQL 16 + pgvector + Nginx)
```bash
cp .env.example .env
docker compose up --build -d
# Frontend: http://localhost:8080  |  Backend Docs: http://localhost:8000/docs
```

### Option C — Single-Container Deploy (Railway / Any Docker Host)
Use `railway.toml` and `03_deploy/docker/railway.Dockerfile`.
1. Mount a persistent volume at `/data`.
2. Set `APP_ENV=production`, `DEBUG=false`, a strong random `JWT_SECRET_KEY`, `DATABASE_URL=sqlite:////data/aei_app.db`, `ANALYTICS_DATABASE_URL=sqlite:////data/aei_analytics.db`, `UPLOAD_STORAGE_DIR=/data/uploads`, `SERVE_FRONTEND_DIR=/app/01_source/frontend/dist`, and `CORS_ORIGINS=https://<your-domain>`.
3. Health check path: `/api/v1/health`.

## Connecting Live Data & Model Providers
1. **Replace Synthetic Fixtures**: Set `SEED_DEMO_DATA=false` in `.env`, create an admin account, and upload enterprise documents (`<= 15 MB`) via `POST /api/v1/documents/upload` or the `/knowledge` UI.
2. **Switch LLM Provider** (via `.env` or Admin UI `/quality`):
   - `deterministic_offline` (default, zero API cost)
   - `gemini` (set `GEMINI_API_KEY`)
   - `openai_compatible` (set `OPENAI_COMPAT_API_KEY`, `OPENAI_COMPAT_BASE_URL`, `OPENAI_COMPAT_MODEL`)
   - `local_ollama` (set `LOCAL_LLM_BASE_URL=http://127.0.0.1:11434/v1`, `LOCAL_LLM_MODEL=qwen3.5:4b`)
3. **Optional Dense Embeddings / Reranker**: Install `.[gpu]` extras and set `EMBEDDING_PROVIDER=sentence_transformers` (`BAAI/bge-small-en-v1.5`, 384-d) and `RERANKER_PROVIDER=cross_encoder`.
4. **Demo Credentials** (only when `SEED_DEMO_DATA=true`): clearly labeled synthetic accounts `admin@aei-demo.org` / `AdminDemo!2026`, `analyst@aei-demo.org` / `AnalystDemo!2026`, `viewer@aei-demo.org` / `ViewerDemo!2026` — disable before production use.

## Verification & Quality Harness
Run all checks before making changes live:
```powershell
powershell -ExecutionPolicy Bypass -File .\03_deploy\scripts\run_checks.ps1
# Live end-to-end verification (starts real backend + Vite preview):
.\01_source\backend\.venv\Scripts\python.exe .\03_deploy\scripts\verify_live_e2e.py
```
Or run individual checks directly:
- Lint & Types: `ruff check` and `mypy app` (from `01_source/backend`)
- Backend Tests: `pytest 02_tests/backend`
- Isolated 14-Case RAG/SQL Eval: `python 02_tests/evaluation/run_eval.py --isolated`
- Frontend: `cd 01_source/frontend && npm run lint && npm run build && npm run test -- --run`

## Safe Local Demo Reset & Docs
- Dry-run reset: `.\03_deploy\scripts\reset_demo.ps1` (add `-ConfirmReset` to delete local SQLite DBs and uploads).
- Reference docs: `_reference/docs/architecture.md`, `_reference/docs/agent_workflow.md`, `_reference/docs/safe_nl_to_sql.md`, `_reference/docs/api_reference.md`, `_reference/docs/demo_walkthrough.md`, `_reference/docs/troubleshooting_and_reset.md`.

## Handling Errors & Guardrail Refusals
- If a SQL query is refused (`sql.refused`), inspect the `audit_logs` entry and rewrite using allowlisted tables/columns with explicit `SELECT` columns and `LIMIT <= 100`.
- If a document query returns `insufficient_evidence`, surface the gap honestly instead of speculating — advise uploading the missing source file into `/knowledge`.
- Note: `01_source/frontend/src/lib/api.ts` targets relative `/api/v1` on non-localhost origins, so production deploys should use same-origin serving (`SERVE_FRONTEND_DIR`) or a reverse proxy.
