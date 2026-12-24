# _router.md — Agentic Enterprise Intelligence System

## 1. Purpose
Route agents and engineers across the modular source code, tests, deployment scripts, shared contracts, and reference knowledge base of the **Agentic Enterprise Intelligence System Using Hybrid Retrieval-Augmented Generation and Large Language Models**.

## 2. Form
**Hybrid** (Sequential software engineering pipeline `01_source/` -> `02_tests/` -> `03_deploy/` combined with a persistent `_reference/` knowledge library and `_shared/` system policies).

## 3. Map
```text
Agentic_enterprise_intelligence/
├── _router.md                       # Root catalog and workspace state (this file)
├── README.md                        # Academic & engineering project overview and setup guide
├── .env.example                     # Safe environment configuration template (no real secrets)
├── .gitignore                       # Git exclusions for venv, node_modules, .env, runtime storage
├── docker-compose.yml               # PostgreSQL + pgvector + backend + frontend services (Phase 8)
├── _reference/                      # Stable reference docs, Mermaid diagrams, and synthetic sample data
│   ├── _index.md                    # Reference library catalog
│   ├── docs/                        # Architecture, data flow, LangGraph, NL-to-SQL, API, demo guides
│   └── sample_data/                 # Clearly labeled synthetic documents and business CSV/XLSX datasets
├── _shared/                         # Cross-cutting schemas, SQL allowlist policy, and citation contracts
│   ├── _index.md                    # Shared contracts catalog
│   ├── citation_contract.md         # Grounding & anti-fabrication rules
│   └── sql_allowlist_policy.md      # Read-only AST & table/column allowlist specification
├── 01_source/                       # Stage 1: Application source code & migrations
│   ├── _contract.md                 # Inputs/outputs contract for Stage 1
│   ├── backend/                     # FastAPI modular backend (auth, ingestion, RAG, LangGraph, SQL, reports)
│   ├── frontend/                    # React + TypeScript + Vite responsive analytics & chat dashboard
│   └── migrations/                  # Alembic migrations & PostgreSQL pgvector / read-only role SQL init
├── 02_tests/                        # Stage 2: Automated tests & evaluation harness
│   ├── _contract.md                 # Inputs/outputs contract for Stage 2
│   ├── backend/                     # Pytest unit & integration suite (auth, RAG, SQL guardrails, graph)
│   ├── frontend/                    # Vitest + React Testing Library UI flow tests
│   └── evaluation/                  # Executable RAG/SQL evaluation harness + optional RAGAS/DeepEval
├── 03_deploy/                       # Stage 3: Infrastructure, PowerShell automation, and CI
│   ├── _contract.md                 # Inputs/outputs contract for Stage 3
│   ├── docker/                      # Dockerfiles & PostgreSQL initialization scripts
│   ├── scripts/                     # Windows PowerShell setup, seed, run, test, eval, and safe-reset scripts
│   └── ci/                          # Continuous integration workflow definitions
└── _archive/                        # Completed phase snapshots and archived experiment outputs
    └── _index.md                    # Archive catalog
```

## 4. Routing Rules
- If the user asks about **system architecture, diagrams, API endpoints, academic metadata, or troubleshooting**, go to `_reference/docs/`.
- If the user asks about **sample enterprise documents or datasets**, go to `_reference/sample_data/`.
- If the user asks about **SQL security rules, allowlisted tables, or citation rules**, go to `_shared/`.
- If the user asks to **modify backend APIs, RAG retrieval, LangGraph agents, or NL-to-SQL**, go to `01_source/backend/`.
- If the user asks to **modify database schema or Alembic migrations**, go to `01_source/migrations/`.
- If the user asks to **modify UI components, charts, or dashboard pages**, go to `01_source/frontend/`.
- If the user asks to **run or add unit/integration tests or RAG/SQL benchmarks**, go to `02_tests/`.
- If the user asks to **setup, seed, containerize, deploy, or reset on Windows 11**, go to `03_deploy/`.

## 5. Current State
- **Active Phase**: Completed (Phases 1–8 implemented and verified)
- **Last Completed Phase**: Phase 8 — Docker Compose, PowerShell Automation, Live E2E Verification & Documentation Audit
- **Verification Status**: Ready for final check run (`ruff`, `mypy`, `pytest`, `run_eval.py`, `vite build`, `eslint`, `vitest`, `verify_live_e2e.py`).
