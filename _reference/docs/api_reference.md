# API Reference & RBAC Matrix

Base prefix: `/api/v1` (interactive OpenAPI docs served at `/docs` when backend is running).

---

## 1. Role-Based Access Control (RBAC) Matrix

| Capability / Endpoint Group | `viewer` | `analyst` | `admin` |
|-----------------------------|----------|-----------|---------|
| Sign in, view own profile (`/auth/login`, `/auth/me`) | Yes | Yes | Yes |
| Register new viewer account (`/auth/register`) | Public | Public | Public |
| Ask hybrid RAG & analytics questions (`/chat/query`, `/chat/sessions`) | Yes | Yes | Yes |
| View documents & chunk metadata (`/documents`) | Yes | Yes | Yes |
| Upload or delete documents (`/documents/upload`, `DELETE /documents/{id}`) | No | Upload + Own Delete | Full |
| View analytics KPIs & run safe NL-to-SQL (`/analytics/*`) | Yes | Yes | Yes |
| Export chat or analytics reports to PDF / CSV (`/reports/*`) | Yes | Yes | Yes |
| View / trigger evaluation runs (`/evaluation/*`) | View | View + Run | View + Run |
| Inspect audit trail & manage user roles (`/admin/audit-logs`, `/admin/users`) | No | No | Yes |

---

## 2. Core Endpoints Overview

| Method | Path | Description |
|--------|------|-------------|
| `GET` | `/api/v1/health` | Service, DB, vector index, provider & GPU readiness check |
| `POST` | `/api/v1/auth/register` | Register a new user (always defaults to `viewer` role) |
| `POST` | `/api/v1/auth/login` | Issue JWT access token (rate-limited, audit-logged) |
| `GET` | `/api/v1/auth/me` | Return authenticated user profile |
| `GET` | `/api/v1/documents` | List ingested documents with chunk counts and metadata |
| `POST` | `/api/v1/documents/upload` | Validate, parse, chunk, embed, and store document (`analyst`/`admin`) |
| `GET` | `/api/v1/documents/{id}/chunks` | Inspect chunks & provenance for a specific document |
| `DELETE` | `/api/v1/documents/{id}` | Remove document, chunks, and stored file (`analyst` owner or `admin`) |
| `POST` | `/api/v1/chat/query` | Execute LangGraph workflow (doc QA / SQL / hybrid) & return citations + trace |
| `GET` | `/api/v1/chat/sessions` | List user's chat sessions |
| `GET` | `/api/v1/chat/sessions/{id}` | Load full message history with citations and traces |
| `GET` | `/api/v1/analytics/overview` | Executive KPIs and chart series from read-only analytics store |
| `GET` | `/api/v1/analytics/schema` | Return allowlisted tables, columns, and sample queries |
| `POST` | `/api/v1/analytics/query` | Run safe NL-to-SQL or validated read-only SQL query |
| `POST` | `/api/v1/reports/export` | Export grounded Q&A or analytics payload to downloadable PDF or CSV |
| `GET` | `/api/v1/evaluation/latest` | Return latest benchmark evaluation scorecard |
| `POST` | `/api/v1/evaluation/run` | Execute benchmark evaluation harness (`analyst`/`admin`) |
| `GET` | `/api/v1/admin/audit-logs` | Paginated security & action audit log (`admin`) |
| `GET` | `/api/v1/admin/users` | List users (`admin`) |
| `PATCH` | `/api/v1/admin/users/{id}/role` | Update user role (`admin`) |
