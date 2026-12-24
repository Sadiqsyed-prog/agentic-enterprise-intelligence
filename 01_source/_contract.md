# Stage 1 Contract — `01_source/`

## Purpose
Contains all production application source code (`backend/`, `frontend/`) and database schema migrations (`migrations/`).

## Inputs
- Approved domain policies in `_shared/` (`sql_allowlist_policy.md`, `citation_contract.md`).
- Reference data models and API specifications in `_reference/docs/`.
- Environment schema defined in root `.env.example`.

## Outputs
- Runnable FastAPI service (`01_source/backend/`).
- Versioned Alembic migrations and pgvector SQL init scripts (`01_source/migrations/`).
- Built React + TypeScript dashboard (`01_source/frontend/`).

## Boundary Rules
- No hardcoded secrets, API keys, or production credentials.
- Business logic lives in typed modular services (`core/`, `db/`, `auth/`, `ingestion/`, `retrieval/`, `analytics/`, `agents/`, `reports/`), never inside route handlers alone.
- Deterministic tools (retrieval, SQL validation, citation checking) remain decoupled from LLM providers.
