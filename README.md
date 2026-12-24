<div align="center">

# Agentic Enterprise Intelligence System

**Hybrid Retrieval-Augmented Generation · Safe NL-to-SQL Analytics · LangGraph Multi-Step Orchestration**

A full-stack enterprise knowledge and analytics platform where authorized users ask natural-language questions over uploaded business documents (`PDF`, `DOCX`, `TXT`, `MD`, `CSV`, `XLSX`) and structured operational tables, receive **evidence-grounded answers with clickable provenance citations**, inspect **step-by-step LangGraph traces**, explore interactive BI dashboards, and export audit-ready **PDF / CSV** reports.

![Python](https://img.shields.io/badge/Python-3.12-3776AB?style=flat-square&logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-REST%20API%20v1-009688?style=flat-square&logo=fastapi&logoColor=white)
![LangGraph](https://img.shields.io/badge/LangGraph-StateGraph-1C3C3C?style=flat-square)
![React](https://img.shields.io/badge/React-19%20%2B%20TypeScript-61DAFB?style=flat-square&logo=react&logoColor=000000)
![Vite](https://img.shields.io/badge/Vite-5.4-646CFF?style=flat-square&logo=vite&logoColor=white)
![TailwindCSS](https://img.shields.io/badge/Tailwind%20CSS-3.4-06B6D4?style=flat-square&logo=tailwindcss&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL%2016-pgvector-4169E1?style=flat-square&logo=postgresql&logoColor=white)
![SQLite](https://img.shields.io/badge/SQLite-Local%20Fallback-003B57?style=flat-square&logo=sqlite&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-Compose%20%2B%20Railway-2496ED?style=flat-square&logo=docker&logoColor=white)
![Eval](https://img.shields.io/badge/RAG%20%26%20SQL%20Eval-14%2F14%20Passed-15803D?style=flat-square)

[Demo Video](#-live-demo--visual-showcase) · [Quick Start](#-quick-start) · [Architecture](#-system-architecture) · [Workflows](#-core-engineering-pipelines) · [API & RBAC](#-api-reference--rbac-matrix) · [Benchmarks](#-evaluation--verification-scorecard)

</div>

> **Synthetic Data Notice:** All sample business documents, revenue figures, tickets, and demo accounts shipped in this repository are **clearly labeled synthetic data** created solely for academic demonstration and reproducible testing.

---

## Live Demo & Visual Showcase

<div align="center">

![ApexCloud Intelligence Cursor-Driven Demo Walkthrough](./_reference/docs/media/apexcloud_demo.gif)

*40.5-second Screen-Studio / NOCA-style cursor-driven walkthrough (1080p 30 fps) with smooth Bezier pointer glides, click ripples, smart auto-zoom, synced click foley, and real UI state transitions.*

**[Watch Full 1080p Demo Video (MP4 with Audio)](./_reference/docs/media/apexcloud_demo.mp4)** · **[Open Interactive Hyperframes Motion Deck](./_reference/docs/media/demo_hyperframes.html)**

</div>

| Executive Overview (`Porcelain Cobalt`) | Executive Overview (`Titanium Dark`) |
| :---: | :---: |
| ![Overview Porcelain Cobalt](./_reference/docs/media/02_overview_cobalt.png) | ![Overview Titanium Dark](./_reference/docs/media/04_overview_obsidian.png) |
| **Multi-Year BI Dashboard (`6Y` · `Mineral Sage`)** | **Ask AI + Verified Cross-Check Panel** |
| ![Dashboard Mineral Sage](./_reference/docs/media/10_dashboard_sage.png) | ![Ask AI Grounded](./_reference/docs/media/07_ask_ai_grounded.png) |
| **Document Vault & Chunk Provenance** | **Governance & Security Audit Ledger** |
| ![Document Vault](./_reference/docs/media/06_documents.png) | ![Governance Audit](./_reference/docs/media/09_governance_audit.png) |

<details>
<summary><b>View more screenshots (Sign-In, Theme Selector, BI Porcelain Cobalt, System Checks)</b></summary>

| Sign-In (`Porcelain Cobalt`) | Live Theme Selector (5 Glass + Neumorphic Themes) |
| :---: | :---: |
| ![Sign In](./_reference/docs/media/01_login.png) | ![Theme Selector](./_reference/docs/media/03_theme_selector.png) |
| **Dashboard (`Porcelain Cobalt`)** | **System Runtime & `14/14` Checks** |
| ![Dashboard Cobalt](./_reference/docs/media/05_dashboard_analytics.png) | ![System Eval](./_reference/docs/media/08_system_eval.png) |

</details>

---

## Table of Contents

- [Live Demo & Visual Showcase](#-live-demo--visual-showcase)

- [Why This Project?](#-why-this-project)
- [Key Features](#-key-features)
- [System Architecture](#-system-architecture)
- [Core Engineering Pipelines](#-core-engineering-pipelines)
  - [Document Ingestion & Hybrid RAG](#1-document-ingestion--hybrid-rag-pipeline)
  - [LangGraph Multi-Step State Machine](#2-langgraph-multi-step-agent-workflow)
  - [Safe NL-to-SQL Defense-in-Depth Gate](#3-safe-nl-to-sql-guardrail-pipeline)
- [Tech Stack](#-tech-stack)
- [Frontend Workspace & Design System](#-frontend-workspace--design-system)
- [Quick Start](#-quick-start)
- [Deployment Options](#-deployment-options)
- [Environment Configuration Reference](#-environment-configuration-reference)
- [Project Structure (ICM Hybrid Architecture)](#-project-structure-icm-hybrid-architecture)
- [API Reference & RBAC Matrix](#-api-reference--rbac-matrix)
- [Evaluation & Verification Scorecard](#-evaluation--verification-scorecard)
- [Security & Anti-Fabrication Guarantees](#-security--anti-fabrication-guarantees)
- [Synthetic Demo Accounts](#-synthetic-demo-accounts)
- [Limitations & Roadmap](#-limitations--roadmap)
- [Documentation Index](#-documentation-index)

---

## Why This Project?

Enterprise teams frequently split decisions across **unstructured files** (strategy memos, financial PDFs, SLA handbooks, Word briefs, Excel workbooks) and **structured databases** (orders, customers, products, support tickets). Standard chatbots hallucinate figures, hide their sources, and expose operational databases to unsafe SQL generation.

This platform solves that by keeping **every retrieval, SQL gate, citation check, and RBAC check deterministic in Python**, while letting configurable LLMs focus strictly on bounded synthesis—explicitly separating:

1. **Retrieved Evidence** — facts anchored directly to verified `[C1..Ck]` document chunks or `[SQL1]` query rows.
2. **Analytical Inference** — clearly labeled interpretation derived from verified context.
3. **Evidence Gaps / Limitations** — surfaced whenever sources are partial or missing instead of fabricating answers.

---

## Key Features

- **Hybrid RAG with Full Provenance**: Combines dense cosine similarity (`pgvector` on PostgreSQL, `numpy` fallback on SQLite) with `rank-bm25` lexical scoring, weighted **Reciprocal Rank Fusion (RRF)**, and configurable reranking (`none`, `lexical_cross`, or optional `cross_encoder`). Every chunk tracks `document_name`, `page_number`, `section_heading`, `sheet_name`, and `row_range`.
- **Explicit LangGraph Orchestration**: Typed `StateGraph` (`intent_planner` → `doc_retriever` / `analytics_sql_agent` → `answer_synthesizer` → `citation_validator` → `report_formatter`) emitting inspectable per-node latencies and status traces to the UI.
- **Least-Privilege Safe NL-to-SQL**: `sqlglot` AST gate allowing single `SELECT` statements only against 5 allowlisted analytics tables, blocking comments, multi-statements, `SELECT *`, and dangerous functions, enforcing `LIMIT <= 100`, `3000 ms` timeout, and executing on read-only DB connections (`aei_readonly` role / SQLite `mode=ro`).
- **Multi-Provider LLM & Local Ollama Support**: Swap seamlessly between `deterministic_offline`, Google `gemini`, `openai_compatible` (Groq, OpenRouter, vLLM, LM Studio, OpenAI), and local `local_ollama` (`qwen3.5:4b` default for 6 GB VRAM hardware).
- **Enterprise Auth, RBAC & Audit Trail**: Argon2id hashing (`pwdlib[argon2]`), JWT auth (`PyJWT`), 3-tier RBAC (`viewer`, `analyst`, `admin`), sliding-window rate limiting, strict upload validation (extension allowlist, magic bytes/encoding, max size, UUID-prefixed non-public storage, SHA-256 checksums), and security audit logging (`audit_logs`).
- **Tactile Multi-Page BI Workspace**: React 19 + TypeScript + Recharts dashboard with Glassmorphism + Neumorphism styling, 5 live selectable color themes, command palette (`⌘K`), cross-check citation inspector, and downloadable **PDF / CSV** report exports.
- **Executable Evaluation Harness**: Built-in 14-case benchmark (`02_tests/evaluation/run_eval.py`) measuring Recall@K, Precision@K, MRR, Citation Grounding, Zero-Fabrication, SQL Policy Accuracy, and latency—plus optional `ragas`/`deepeval` hooks.

---

## System Architecture

```mermaid
flowchart TB
    subgraph Client["React 19 + TypeScript Dashboard (01_source/frontend)"]
        UI_Auth["Sign-In & Role Context (/login)"]
        UI_Overview["Executive Overview (/overview)"]
        UI_Dash["Dashboard: KPIs, SQL Explorer, Data Sources (/analytics)"]
        UI_Docs["Document Manager & Chunk Preview (/knowledge)"]
        UI_Chat["Ask AI Workspace + Trace & Citation Drawer (/intelligence)"]
        UI_Eval["System Runtime & Quality Checks (/quality)"]
        UI_Gov["Admin Governance & Audit Ledger (/governance)"]
    end

    subgraph API["FastAPI Modular Backend (01_source/backend)"]
        Gateway["REST API v1 · JWT Auth · RBAC · Rate Limiter · CORS"]
        Ingest["Ingestion Service\nPDF / DOCX / TXT / MD / CSV / XLSX"]
        Hybrid["Hybrid Retrieval Engine\nVector Cosine + BM25 + RRF + Reranker"]
        Orchestrator["LangGraph StateGraph Orchestrator"]
        SafeSQL["NL-to-SQL + sqlglot AST Policy Gate"]
        Reports["Report Exporter (ReportLab PDF / CSV)"]
        Eval["Evaluation Harness (14-case Benchmark)"]
        Audit["Audit Trail Service"]
    end

    subgraph Storage["Data & File Persistence"]
        AppDB[("Primary App DB\nPostgreSQL 16 + pgvector\n(or SQLite local fallback)")]
        ReadOnlyDB[("Read-Only Analytics DB\naei_readonly role / mode=ro URI")]
        FileStore["Validated Upload Store\n(UUID-prefixed, non-public)"]
    end

    subgraph Providers["Configurable Model Providers"]
        LLM["LLM Abstraction\ndeterministic_offline | gemini | openai_compatible | local_ollama"]
        Embed["Embedding Abstraction\nlocal_hash (384-d) | BGE-small | API"]
    end

    Client -->|HTTPS JSON + Bearer JWT| Gateway
    Gateway --> Ingest
    Gateway --> Orchestrator
    Gateway --> SafeSQL
    Gateway --> Reports
    Gateway --> Eval
    Gateway --> Audit

    Ingest --> Embed
    Ingest --> FileStore
    Ingest --> AppDB

    Orchestrator --> Hybrid
    Orchestrator --> SafeSQL
    Orchestrator --> LLM

    Hybrid --> Embed
    Hybrid --> AppDB

    SafeSQL -->|SELECT-only · Allowlisted · Timeout| ReadOnlyDB
    Audit --> AppDB
```

---

## Core Engineering Pipelines

### 1. Document Ingestion & Hybrid RAG Pipeline

```mermaid
flowchart LR
    Upload["1. Upload File\n(PDF/DOCX/TXT/MD/CSV/XLSX)"] --> Validate["2. Validate Extension,\nMagic Bytes & Size <= 15 MB"]
    Validate --> Store["3. UUID-Prefixed Store\n+ SHA-256 Checksum"]
    Store --> Parse["4. Provenance Extraction\n(Page / Section / Sheet / Rows)"]
    Parse --> Chunk["5. Metadata-Aware Chunking\n(750 chars, 120 overlap)"]
    Chunk --> Embed["6. 384-d Embeddings\nPersist to document_chunks"]

    Query["User Query + Mode"] --> Vector["Vector Search\n(Cosine Similarity)"]
    Query --> BM25["BM25 Lexical Search\n(rank-bm25)"]
    Vector --> RRF["Reciprocal Rank Fusion (RRF)\n0.55 Vector · 0.45 BM25"]
    BM25 --> RRF
    RRF --> Rerank["Optional Reranker\n(lexical_cross / cross_encoder)"]
    Rerank --> Cited["Provenance-Tagged\nEvidence [C1..Ck]"]
```

### 2. LangGraph Multi-Step Agent Workflow

```mermaid
stateDiagram-v2
    [*] --> intent_planner
    intent_planner --> refused_end: Unsafe / Policy Violation
    intent_planner --> doc_retriever: mode = doc_qa or hybrid
    intent_planner --> analytics_sql_agent: mode = analytics_sql

    doc_retriever --> analytics_sql_agent: mode = hybrid
    doc_retriever --> answer_synthesizer: mode = doc_qa

    analytics_sql_agent --> answer_synthesizer: SQL executed or gracefully refused

    answer_synthesizer --> citation_validator: Draft structured answer
    citation_validator --> report_formatter: Verified citations + grounding_status
    report_formatter --> [*]: Answer + Sources + SQL + Trace

    refused_end --> [*]
```

| Node | Type | Responsibility |
| --- | --- | --- |
| `intent_planner` | Deterministic guard + routing | Blocks prompt-injection / DML attempts; routes to `doc_qa`, `analytics_sql`, `hybrid`, or `refused`. |
| `doc_retriever` | Deterministic tool | Executes hybrid vector + BM25 + RRF + reranking over authorized documents (`[C1..Ck]`). |
| `analytics_sql_agent` | Hybrid NL → SQL + AST Gate | Generates candidate `SELECT`, enforces `sqlglot` allowlist policy, runs on read-only DB (`[SQL1]`). |
| `answer_synthesizer` | Configurable LLM provider | Outputs separated **Retrieved Evidence**, **Analytical Inference**, and **Evidence Gaps**. |
| `citation_validator` | Deterministic verifier | Strips unverified `[C*]` / `[SQL*]` markers; sets `grounding_status` (`grounded`, `partially_grounded`, `insufficient_evidence`, `refused`). |
| `report_formatter` | Deterministic formatter | Attaches chart specs, downloadable export structure, and per-step `agent_trace` latencies. |

### 3. Safe NL-to-SQL Guardrail Pipeline

```mermaid
flowchart TD
    Q["Natural-Language Analytics Question"] --> Pre["1. Pre-Parse Safety Check\n(Reject DDL/DML, multi-statements, SQL comments)"]
    Pre -->|Unsafe| Ref["Refuse + Log to audit_logs"]
    Pre -->|Clean| Gen["2. Schema-Aware NL-to-SQL Translator"]
    Gen --> Parse["3. sqlglot AST Parser"]
    Parse -->|Parse error or >1 stmt| Ref
    Parse --> Gate

    subgraph Gate["4. Deterministic AST Policy Gate"]
        P1["Root node is SELECT (or safe UNION of SELECTs)"]
        P2["Tables strictly inside 5-table allowlist"]
        P3["Columns strictly inside table allowlist"]
        P4["No SELECT * wildcard (COUNT(*) allowed)"]
        P5["No blocked functions (pg_sleep, lo_import, dblink...)"]
        P6["Mandatory LIMIT <= 100"]
    end

    Gate -->|Any failure| Ref
    Gate -->|All pass| Exec["5. Least-Privilege Read-Only Execution\n(aei_readonly / SQLite mode=ro · 3000 ms timeout)"]
    Exec --> Out["6. Bounded Rows + Chart Spec + SQL Citation"]
```

**Allowlisted Analytics Tables:** `departments`, `products`, `customers`, `sales_orders`, `support_tickets`.  
**Explicitly Denied:** Operational tables (`users`, `audit_logs`, `documents`, `document_chunks`, `chat_sessions`, `chat_messages`, `alembic_version`) and system catalogs (`pg_catalog`, `information_schema`, `sqlite_master`, `sqlite_schema`, etc.).

---

## Tech Stack

| Layer | Technologies |
| --- | --- |
| **Backend API** | Python 3.12 (requires `>=3.10`), FastAPI, Uvicorn, Pydantic v2, SQLAlchemy 2.0, Alembic |
| **Agent & RAG** | LangGraph (`StateGraph`), `langchain-core`, `sqlglot`, `rank-bm25`, `numpy`, `httpx` |
| **Document Parsing & Exports** | `pypdf`, `python-docx`, `openpyxl`, `reportlab` (PDF), CSV streaming |
| **Auth & Security** | `pwdlib[argon2]`, `PyJWT`, `email-validator`, sliding-window rate limiting, audit ledger |
| **Databases** | PostgreSQL 16 + `pgvector` (Docker / production), SQLite (zero-Docker local & single-container fallback) |
| **Frontend UI** | React 19, TypeScript 5.7, Vite 5.4, Tailwind CSS 3.4, Recharts 2.15, Lucide Icons |
| **Optional Extras** | `[gpu]`: `sentence-transformers` (`BAAI/bge-small-en-v1.5`, `cross-encoder/ms-marco-MiniLM-L-6-v2`) · `[eval]`: `ragas`, `deepeval` |
| **Quality & Tooling** | `ruff`, `mypy`, `pytest`, `vitest`, React Testing Library, ESLint, live E2E script |
| **Deployment** | Docker Compose + Nginx, single-container Railway Dockerfile (`railway.toml`), Windows PowerShell scripts |

---

## Frontend Workspace & Design System

| Route | Sidebar Label | Purpose |
| --- | --- | --- |
| `/overview` | **Overview** | Executive KPI cards, multi-year revenue trajectory, regional bar breakdown, recent files & questions, quick-ask bar |
| `/analytics` | **Dashboard** | Segmented BI workspace: **KPIs & Charts** (`1Y \| 3Y \| All \| Yearly`), **SQL Explorer** (`/analytics/sql-lab`), **Data Sources** (`/analytics/connectors`) |
| `/knowledge` | **Documents** | Drag-and-drop upload bay (`PDF`/`DOCX`/`TXT`/`MD`/`CSV`/`XLSX`), indexed file list, metadata & chunk provenance viewer |
| `/intelligence` | **Ask AI** | Multi-turn workspace (`Auto \| Documents \| Data & SQL \| Both`), **Focused / Timeline** views, side-by-side **Cross-Check Panel** (sources, SQL chart/table, LangGraph trace), PDF/CSV export |
| `/quality` | **System** | Runtime health, active DB/model readout, local Ollama probe, Admin LLM provider switch, one-click benchmark runner |
| `/governance` | **Governance** *(Admin)* | User role management (`viewer`/`analyst`/`admin`) and filterable security audit trail |

- **Glassmorphism + Tactile Neumorphism** design system with ambient backdrop refraction, translucent specular card rims, carved inset inputs/wells, and raised tactile tabs.
- **5 Live Color Themes** selectable from the header palette switcher: **Porcelain Cobalt** *(default)*, **Titanium Dark**, **Mineral Sage**, **Limestone Clay**, and **Platinum Indigo**.
- **Keyboard Quick Jump**: Press `⌘K` / `Ctrl+K` to jump across workspace pages, threads, and indexed documents.

---

## Quick Start

### Option A: Windows 11 Local Quick-Start (Zero Docker Required)

Uses lightweight SQLite + `local_hash` embeddings + `deterministic_offline` synthesis out of the box—no paid API keys or large model downloads required.

```powershell
# 1. One-time environment & dependency setup
powershell -ExecutionPolicy Bypass -File .\03_deploy\scripts\setup.ps1

# 2. Terminal 1 — Start FastAPI backend (http://127.0.0.1:8000 | Swagger: /docs)
powershell -ExecutionPolicy Bypass -File .\03_deploy\scripts\dev_backend.ps1

# 3. Terminal 2 — Start React/Vite frontend (http://localhost:5173)
powershell -ExecutionPolicy Bypass -File .\03_deploy\scripts\dev_frontend.ps1
```

### Option B: Docker Compose (PostgreSQL 16 + pgvector + Backend + Nginx Frontend)

```powershell
Copy-Item .env.example .env -ErrorAction SilentlyContinue
docker compose up --build -d
# Frontend: http://localhost:8080  |  Backend API Docs: http://localhost:8000/docs
```

### Run All Checks & Evaluation Benchmark

```powershell
# Runs: ruff -> mypy -> pytest -> isolated RAG/SQL eval -> vite build -> eslint -> vitest
powershell -ExecutionPolicy Bypass -File .\03_deploy\scripts\run_checks.ps1

# Full live end-to-end check (spawns real Uvicorn + Vite preview + API/SQL/PDF/eval tests)
.\01_source\backend\.venv\Scripts\python.exe .\03_deploy\scripts\verify_live_e2e.py
```

### Safe Local Demo Reset

```powershell
# Dry run (preview only):
powershell -ExecutionPolicy Bypass -File .\03_deploy\scripts\reset_demo.ps1

# Actually reset local SQLite demo DBs and uploaded files:
powershell -ExecutionPolicy Bypass -File .\03_deploy\scripts\reset_demo.ps1 -ConfirmReset
```

---

## Deployment Options

| Target | Config File | Notes |
| --- | --- | --- |
| **Railway (Single Container)** | [`railway.toml`](./railway.toml) & [`railway.Dockerfile`](./03_deploy/docker/railway.Dockerfile) | Builds React `dist/` in Stage 1 and serves both `/api/v1/*` and the SPA from FastAPI in Stage 2 (`SERVE_FRONTEND_DIR=/app/01_source/frontend/dist`). Mount a persistent Volume at `/data` and set `DATABASE_URL=sqlite:////data/aei_app.db`, `ANALYTICS_DATABASE_URL=sqlite:////data/aei_analytics.db`, `UPLOAD_STORAGE_DIR=/data/uploads`, plus a strong `JWT_SECRET_KEY`. Healthcheck: `/api/v1/health`. |
| **Docker Compose (Self-Hosted)** | [`docker-compose.yml`](./docker-compose.yml) | Runs `pgvector/pgvector:pg16`, FastAPI backend (`:8000`), and Nginx frontend (`:8080`) with named volumes `aei_pgdata` and `aei_uploads`. |
| **CI Pipeline Template** | [`03_deploy/ci/ci.yml`](./03_deploy/ci/ci.yml) | Full backend + frontend GitHub Actions workflow. Copy to `.github/workflows/ci.yml` to enable automatic runs on push/PR. |

> **Hosting Tip:** Static hosts like Cloudflare Pages, Netlify, or Vercel can serve the Vite frontend (`01_source/frontend/dist`), while the Python FastAPI backend (`01_source/backend`) requires a persistent container/server host such as Railway or a Docker VPS. In production on a non-localhost domain, the frontend calls relative `/api/v1` ([`api.ts`](./01_source/frontend/src/lib/api.ts#L19-L27)), so single-origin serving or a reverse proxy for `/api/` is recommended.

---

## Environment Configuration Reference

Copy [`.env.example`](./.env.example) to `.env` for local overrides (never commit `.env`).

| Variable | Default (`.env.example`) | Description |
| --- | --- | --- |
| `APP_ENV` / `DEBUG` | `development` / `true` | Runtime mode (`development`, `test`, `production`) |
| `JWT_SECRET_KEY` | dev placeholder | **Must replace** in production (`python -c "import secrets; print(secrets.token_urlsafe(48))"`) |
| `CORS_ORIGINS` | `http://localhost:5173,http://127.0.0.1:5173` | Comma-separated allowed browser origins |
| `SEED_DEMO_DATA` | `true` | Creates synthetic demo users/docs/analytics rows on startup (`false` for live real data) |
| `DATABASE_URL` | `sqlite:///./data/aei_app.db` | Primary app DB (PostgreSQL + `pgvector` or SQLite) |
| `ANALYTICS_DATABASE_URL` | `sqlite:///./data/aei_analytics.db` | Read-only analytics DB for NL-to-SQL (`aei_readonly` on Postgres) |
| `ANALYTICS_MAX_ROWS` / `ANALYTICS_STATEMENT_TIMEOUT_MS` | `100` / `3000` | Row cap and execution timeout enforced by SQL gate |
| `UPLOAD_STORAGE_DIR` / `MAX_UPLOAD_SIZE_MB` | `./storage/uploads` / `15` | Non-public upload storage path and size limit |
| `CHUNK_SIZE_CHARS` / `CHUNK_OVERLAP_CHARS` | `750` / `120` | Metadata-aware text chunking window |
| `LLM_PROVIDER` | `deterministic_offline` | `deterministic_offline` \| `gemini` \| `openai_compatible` \| `local_ollama` |
| `GEMINI_API_KEY` / `OPENAI_COMPAT_API_KEY` | *(empty)* | Optional hosted LLM credentials |
| `LOCAL_LLM_BASE_URL` / `LOCAL_LLM_MODEL` | `http://127.0.0.1:11434/v1` / `qwen3.5:4b` | Optional local Ollama / OpenAI-compatible server (6 GB VRAM friendly) |
| `EMBEDDING_PROVIDER` / `EMBEDDING_MODEL` | `local_hash` / `BAAI/bge-small-en-v1.5` | `local_hash` (zero download) \| `sentence_transformers` \| `gemini` \| `openai_compatible` |
| `RERANKER_PROVIDER` | `lexical_cross` | `none` \| `lexical_cross` \| `cross_encoder` |
| `HYBRID_VECTOR_WEIGHT` / `HYBRID_BM25_WEIGHT` / `HYBRID_RRF_K` | `0.55` / `0.45` / `60` | Reciprocal Rank Fusion tuning parameters |
| `SERVE_FRONTEND_DIR` | *(unset)* | Optional path to built Vite `dist/` for single-container SPA serving (set in `railway.Dockerfile`) |

---

## Project Structure (ICM Hybrid Architecture)

This repository follows **Interpretable Context Methodology (ICM)** — see [`_router.md`](./_router.md) for routing rules and stage contracts.

```text
Agentic_enterprise_intelligence/
├── _router.md                       # Root catalog, ICM map & routing rules
├── README.md                        # Project overview, architecture & setup (this file)
├── .env.example                     # Safe environment config template (no secrets)
├── .dockerignore                    # Docker build exclusions
├── docker-compose.yml               # PostgreSQL 16 + pgvector + backend + Nginx frontend
├── railway.toml                     # Railway single-container Dockerfile deploy config
├── 01_source/                       # Stage 1: Application source code & migrations
│   ├── backend/                     # FastAPI modular app (core, db, auth, ingestion, retrieval,
│   │   ├── app/                     #   analytics, agents, reports, evaluation, admin, api)
│   │   ├── pyproject.toml           # Dependencies, extras ([dev],[gpu],[eval]), ruff/mypy/pytest
│   │   └── requirements.txt
│   ├── frontend/                    # React 19 + TypeScript + Vite + Tailwind + Recharts UI
│   │   └── src/components/          # Multi-page views, Cross-Check Panel, ThemeSelector, Charts
│   └── migrations/                  # Alembic migrations & PostgreSQL pgvector/RO role SQL init
├── 02_tests/                        # Stage 2: Automated tests & benchmark harness
│   ├── backend/                     # 5 Pytest modules (28 unit/integration tests)
│   ├── frontend/                    # Vitest + React Testing Library suite (4 tests)
│   └── evaluation/                  # benchmark_qa.json (14 cases) + run_eval.py
├── 03_deploy/                       # Stage 3: Infrastructure, scripts & CI definition
│   ├── docker/                      # backend.Dockerfile, frontend.Dockerfile, railway.Dockerfile, nginx.conf
│   ├── scripts/                     # setup, dev_backend, dev_frontend, run_checks, reset_demo, verify_live_e2e
│   └── ci/ci.yml                    # GitHub Actions CI definition
├── _reference/                      # Stable design docs, Mermaid guides & synthetic sample data
│   ├── docs/                        # Architecture, agent workflow, NL-to-SQL, API, walkthrough, reset
│   ├── design/                      # Design specs & handoff contracts
│   └── sample_data/                 # Synthetic MD/TXT/PDF/DOCX/CSV/XLSX enterprise corpus
├── _shared/                         # Cross-cutting contracts (citation_contract, sql_allowlist_policy)
└── _archive/                        # Saved benchmark scorecards (latest_eval_report.json / .md)
```

---

## API Reference & RBAC Matrix

Base prefix: `/api/v1` · Interactive OpenAPI docs: `/docs`

| Capability | Endpoint(s) | `viewer` | `analyst` | `admin` |
| --- | --- | :---: | :---: | :---: |
| Health & readiness | `GET /health` | Public | Public | Public |
| Auth & profile | `POST /auth/register`, `POST /auth/login`, `GET /auth/me` | Yes | Yes | Yes |
| Hybrid RAG & SQL chat | `POST /chat/query`, `GET /chat/sessions`, `GET /chat/sessions/{id}` | Yes | Yes | Yes |
| View docs & chunks | `GET /documents`, `GET /documents/{id}/chunks` | Yes | Yes | Yes |
| Upload / delete docs | `POST /documents/upload`, `DELETE /documents/{id}` | — | Upload + Own | Full |
| Analytics & safe SQL | `GET /analytics/overview`, `GET /analytics/schema`, `POST /analytics/query` | Yes | Yes | Yes |
| PDF / CSV report export | `POST /reports/export` | Yes | Yes | Yes |
| Evaluation benchmark | `GET /evaluation/latest`, `POST /evaluation/run` | View | View + Run | View + Run |
| Audit logs & RBAC admin | `GET /admin/audit-logs`, `GET /admin/users`, `PATCH /admin/users/{id}/role` | — | — | Yes |

Full request/response reference: [`_reference/docs/api_reference.md`](./_reference/docs/api_reference.md).

---

## Evaluation & Verification Scorecard

Latest verified local run saved in [`_archive/latest_eval_report.json`](./_archive/latest_eval_report.json) (`local_hash` embeddings, `lexical_cross` reranker):

| Metric | Score |
| --- | --- |
| **Benchmark Cases Passed** | **14 / 14** (`100%`) |
| **Retrieval Recall@K** | `100%` (`1.0000`) |
| **Retrieval Precision@K** | `47.92%` (`0.4792`) |
| **Mean Reciprocal Rank (MRR)** | `0.9167` |
| **Citation Grounding Rate** | `100%` (`1.0000`) |
| **Zero-Fabrication Pass Rate** | `100%` (`1.0000`) |
| **SQL Policy Accuracy** | `100%` (`1.0000`) |
| **Average / P95 Latency** | `43.86 ms` / `93.99 ms` *(offline deterministic harness; live cloud Gemini API round-trips add network latency, e.g. `~7.17 s` P95 in live screenshot above)* |

Latest automated check suite results:

| Suite | Command | Result |
| --- | --- | --- |
| Backend Lint | `ruff check` | All checks passed |
| Backend Type Check | `mypy app` | `0` issues across `54` source files |
| Backend Tests | `pytest 02_tests/backend` | `28 / 28` passed |
| Frontend Build & Lint | `tsc -b && vite build` · `eslint .` | Passed (`0` errors) |
| Frontend Tests | `vitest run --run` | `4 / 4` passed |
| Live E2E Stack | `python 03_deploy/scripts/verify_live_e2e.py` | Passed (health, hybrid query, SQL refusal, PDF export, 14/14 eval, audit trail, Vite preview `200`) |

---

## Security & Anti-Fabrication Guarantees

- **Strict Read-Only SQL Gate**: Single `SELECT` AST enforced by `sqlglot`, 5-table/column allowlist, zero SQL comments, zero `SELECT *`, blocked system functions, automatic row caps (`<= 100`), `3000 ms` timeout, and least-privilege read-only DB role/URI.
- **Zero-Fabrication Citations**: `citation_validator` strips any hallucinated `[C*]` / `[SQL*]` tag not present in the current run's verified evidence set and assigns `insufficient_evidence` when sources don't cover the question.
- **Upload Safety**: Enforces extension allowlist, size limits (`<= 15 MB`), magic-byte/encoding checks, SHA-256 checksums, and UUID-prefixed non-public storage.
- **Access Control & Auditing**: Passwords hashed with Argon2id, JWT-authenticated routes, server-enforced RBAC, sliding-window rate limiting, and audit logging on auth, uploads, queries, and refused SQL attempts.
- **No Committed Secrets**: `.env`, `*.db`, runtime `storage/`, `.venv/`, `node_modules/`, `dist/`, and `*.tsbuildinfo` are excluded via [`.gitignore`](./.gitignore) and [`.dockerignore`](./.dockerignore).

---

## Synthetic Demo Accounts

Created automatically on startup when `SEED_DEMO_DATA=true` (default in `.env.example`):

| Role | Email | Password |
| --- | --- | --- |
| **Admin** | `admin@aei-demo.org` | `AdminDemo!2026` |
| **Analyst** | `analyst@aei-demo.org` | `AnalystDemo!2026` |
| **Viewer** | `viewer@aei-demo.org` | `ViewerDemo!2026` |

> Always set `SEED_DEMO_DATA=false` and configure a strong random `JWT_SECRET_KEY` before using real enterprise data.

---

## Limitations & Roadmap

### Current Limitations
- `deterministic_offline` mode provides reproducible structural synthesis and strict citation grounding without external LLM keys, but phrasing is extractive/rule-based until configured with `gemini`, `openai_compatible`, or `local_ollama`.
- Optional `ragas` / `deepeval` scorers require installing the `.[eval]` extra and an external LLM API key; otherwise the harness reports `not_installed` honestly without fabricating scores.
- PostgreSQL `pgvector` mode in [`docker-compose.yml`](./docker-compose.yml) requires Docker Desktop; local zero-Docker development uses SQLite with `numpy` cosine similarity fallback.
- GitHub Actions workflow lives at [`03_deploy/ci/ci.yml`](./03_deploy/ci/ci.yml) and must be copied to `.github/workflows/ci.yml` to run automatically on GitHub pushes/PRs.

### Roadmap
- [x] Hybrid vector + BM25 + RRF retrieval with multi-format provenance (`PDF`, `DOCX`, `TXT`, `MD`, `CSV`, `XLSX`)
- [x] Explicit LangGraph multi-step orchestration with inspectable execution trace & citation validator
- [x] AST-gated read-only NL-to-SQL engine & PDF/CSV report exports
- [x] Multi-page React 19 BI dashboard with Glass + Neumorphic theming (5 live palettes)
- [x] Single-container Railway Dockerfile + `railway.toml` + persistent volume support
- [ ] Optional live PostgreSQL + `pgvector` deployment template & automated `.github/workflows/ci.yml` activation
- [ ] Live third-party SaaS/ERP connectors replacing synthetic demo datasets
- [ ] Full GPU cross-encoder reranking & RAGAS/DeepEval benchmark runs in CI

---

## Documentation Index

- [System Architecture & Data Flow Diagrams](./_reference/docs/architecture.md)
- [LangGraph Agent Workflow](./_reference/docs/agent_workflow.md)
- [Safe NL-to-SQL Guardrail Pipeline](./_reference/docs/safe_nl_to_sql.md)
- [API Reference & RBAC Matrix](./_reference/docs/api_reference.md)
- [Demo Walkthrough](./_reference/docs/demo_walkthrough.md)
- [Troubleshooting & Safe Reset Guide](./_reference/docs/troubleshooting_and_reset.md)
- [Shared Policy: Citation Contract](./_shared/citation_contract.md) · [SQL Allowlist Policy](./_shared/sql_allowlist_policy.md)
