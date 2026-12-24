# Agentic Enterprise Intelligence System Using Hybrid Retrieval-Augmented Generation and Large Language Models

> **Academic Project Metadata**
> - **Institution**: Aditya College of Engineering
> - **Department**: Department of Computer Science and Engineering
> - **Academic Year**: 2026–27
> - **Batch**: CS20
> - **Project Guide**: Mr. D. Ramchandra Reddy
> - **Team Roll Numbers**: `238P1A05A4`, `238P1A05C1`, `238P1A0566`, `238P1A0569`

---

## Overview

The **Agentic Enterprise Intelligence System** is a secure enterprise knowledge and analytics platform where authorized users ask natural-language questions over uploaded business documents (`PDF`, `DOCX`, `TXT`, `Markdown`, `CSV`, `XLSX`) and structured enterprise data, receive evidence-grounded answers with verifiable citations, inspect multi-step LangGraph reasoning traces, explore analytics dashboards, and export structured reports (`PDF` / `CSV`).

All sample documents, organizational figures, and demo credentials shipped in this repository are **clearly labeled synthetic data** created solely for academic demonstration and reproducible testing.

---

## Core Capabilities

1. **Hybrid Retrieval-Augmented Generation (RAG)**
   - Metadata-aware ingestion for PDF, DOCX, TXT/Markdown, CSV, and XLSX with provenance (`document_name`, `page_number`, `section_heading`, `sheet_name`, `row_range`).
   - Dual retrieval combining dense semantic vectors (`pgvector` cosine similarity on PostgreSQL, with `numpy` cosine similarity fallback in local SQLite mode) and BM25 lexical scoring (`rank-bm25`).
   - Reciprocal Rank Fusion (RRF) + configurable reranking (`none`, `lexical_cross`, or optional `cross_encoder`).
2. **Explicit LangGraph Multi-Step Orchestration**
   - Typed `StateGraph` (`01_source/backend/app/agents/graph.py`) routing across `intent_planner` -> `doc_retriever` / `analytics_sql_agent` -> `answer_synthesizer` -> `citation_validator`.
   - Deterministic guardrails and tools remain strictly decoupled from LLM text synthesis.
   - Every response exposes an inspectable execution trace and explicitly separates **Retrieved Evidence**, **Analytical Inference**, and **Evidence Gaps / Limitations**.
3. **Least-Privilege Safe NL-to-SQL Analytics**
   - `sqlglot` AST policy gate: single `SELECT` statements only, strict 5-table/column allowlist (`departments`, `products`, `customers`, `sales_orders`, `support_tickets`), comment & multi-statement rejection, wildcard `SELECT *` blocking, mandatory row caps (`<= 100`), execution timeout (`3000 ms`), and least-privilege read-only DB connections (`aei_readonly` on PostgreSQL / `mode=ro` URI on SQLite).
   - Automatic refusal and audit logging (`sql.refused`) for unsafe or out-of-policy queries.
4. **Enterprise Security, RBAC & Governance**
   - JWT authentication (`PyJWT`), Argon2id password hashing (`pwdlib[argon2]`), and role-based access control (`admin`, `analyst`, `viewer`) enforced on protected routes.
   - Upload validation (size limits, extension allowlist, magic-byte/encoding checks, UUID-prefixed non-public storage, SHA-256 checksums), CORS restriction, sliding-window rate limiting, and audit trail logging.
5. **Evaluation & Reproducibility**
   - Executable benchmark harness (`02_tests/evaluation/run_eval.py`) computing Retrieval Recall@K, Precision@K, MRR, Citation Grounding Rate, Zero-Fabrication verification, SQL Policy accuracy, and latency, plus optional RAGAS/DeepEval configuration detection behind optional `[eval]` dependencies.

---

## Workspace Layout (ICM Hybrid Architecture)

See [`_router.md`](./_router.md) for the complete Interpretable Context Methodology (ICM) map and routing rules.

- `01_source/backend/` — FastAPI modular backend (`core/`, `db/`, `auth/`, `ingestion/`, `retrieval/`, `analytics/`, `agents/`, `reports/`, `evaluation/`, `admin/`)
- `01_source/migrations/` — Alembic schema migrations & PostgreSQL `pgvector` / `aei_readonly` SQL init
- `01_source/frontend/` — React + TypeScript + Vite + Tailwind + Recharts dashboard
- `02_tests/` — Pytest unit/integration tests, Vitest frontend tests, and RAG/SQL evaluation harness
- `03_deploy/` — Dockerfiles, Nginx reverse-proxy, Windows PowerShell scripts, and CI pipeline config
- `_reference/docs/` — System architecture, data flow, agent workflow, safe NL-to-SQL diagrams, API reference, and demo walkthrough
- `_reference/sample_data/` — Clearly labeled synthetic enterprise documents and CSV/XLSX datasets
- `_shared/` — SQL allowlist policy and citation contract specifications

---

## Documentation Index

- [System Architecture & Data Flow Diagrams](./_reference/docs/architecture.md)
- [LangGraph Agent Workflow](./_reference/docs/agent_workflow.md)
- [Safe NL-to-SQL Guardrail Pipeline](./_reference/docs/safe_nl_to_sql.md)
- [API Reference & RBAC Matrix](./_reference/docs/api_reference.md)
- [Troubleshooting & Safe Reset Guide](./_reference/docs/troubleshooting_and_reset.md)
- [Demo Walkthrough](./_reference/docs/demo_walkthrough.md)

---

## Hardware & Provider Design (Windows 11, 16 GB RAM, RTX 4050 6 GB)

- **Default Lightweight Mode**: Ships configured with `LLM_PROVIDER=deterministic_offline` and `EMBEDDING_PROVIDER=local_hash` so the entire platform runs immediately on Windows 11 without requiring large local model downloads or paid API credits.
- **Hosted Free-Tier LLMs**: Set `LLM_PROVIDER=gemini` (with `GEMINI_API_KEY`) or `LLM_PROVIDER=openai_compatible` (with `OPENAI_COMPAT_API_KEY` and `OPENAI_COMPAT_BASE_URL`, supporting Groq, OpenRouter, or local Ollama).
- **GPU Acceleration (Optional)**: On an RTX 4050 (6 GB VRAM), install the optional `[gpu]` extra (`sentence-transformers`) and set `EMBEDDING_PROVIDER=sentence_transformers` (`BAAI/bge-small-en-v1.5`, ~130 MB) and `RERANKER_PROVIDER=cross_encoder` (`cross-encoder/ms-marco-MiniLM-L-6-v2`, ~90 MB) with `EMBEDDING_DEVICE=auto`.

---

## Copy-Paste Windows 11 PowerShell Setup & Run Commands

### Option A: Local Quick-Start (Lightweight SQLite Mode, Zero Docker Required)

1. **One-time environment & dependency setup**:
   ```powershell
   powershell -ExecutionPolicy Bypass -File .\03_deploy\scripts\setup.ps1
   ```
2. **Start Backend (Terminal 1)** — serves API at `http://127.0.0.1:8000` and Swagger UI at `http://127.0.0.1:8000/docs`:
   ```powershell
   powershell -ExecutionPolicy Bypass -File .\03_deploy\scripts\dev_backend.ps1
   ```
3. **Start Frontend (Terminal 2)** — serves React UI at `http://localhost:5173`:
   ```powershell
   powershell -ExecutionPolicy Bypass -File .\03_deploy\scripts\dev_frontend.ps1
   ```

### Option B: Docker Compose (PostgreSQL 16 + pgvector + Backend + Frontend)

```powershell
Copy-Item .env.example .env -ErrorAction SilentlyContinue
docker compose up --build -d
# Frontend: http://localhost:8080 | Backend API Docs: http://localhost:8000/docs
```

### Run All Verification Checks & Benchmark Evaluation

```powershell
powershell -ExecutionPolicy Bypass -File .\03_deploy\scripts\run_checks.ps1
```

### Safe Non-Destructive Local Reset

```powershell
# Preview what would be cleared (dry run):
powershell -ExecutionPolicy Bypass -File .\03_deploy\scripts\reset_demo.ps1
# Actually reset local SQLite demo DBs and runtime uploads:
powershell -ExecutionPolicy Bypass -File .\03_deploy\scripts\reset_demo.ps1 -ConfirmReset
```

---

## Clearly Labeled Synthetic Demo Accounts

When `SEED_DEMO_DATA=true` (default in `.env.example`), startup creates three synthetic demo accounts:
- **Admin**: `admin@aei-demo.org` / `AdminDemo!2026`
- **Analyst**: `analyst@aei-demo.org` / `AnalystDemo!2026`
- **Viewer**: `viewer@aei-demo.org` / `ViewerDemo!2026`

Change or disable `SEED_DEMO_DATA=false` and set a strong `JWT_SECRET_KEY` before any non-demo deployment.

---

## Limitations & Reproducibility Notes

- `deterministic_offline` mode provides reproducible structural synthesis and strict citation grounding without external LLM API keys; natural-language phrasing is extractive/rule-based rather than generative until `LLM_PROVIDER` is configured to `gemini` or `openai_compatible`.
- Optional RAGAS / DeepEval metrics require installing `.[eval]` extras plus an external LLM API key; when absent, the evaluation harness explicitly reports their status as `not_installed` or `skipped` without fabricating scores.
- Live PostgreSQL+pgvector execution in `docker-compose.yml` depends on Docker Desktop running on the host.
