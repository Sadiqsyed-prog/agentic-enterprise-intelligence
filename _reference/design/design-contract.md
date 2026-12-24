# Design Contract & Architectural Plan

## 1. Goal & Target Artifact

Upgrade **ApexCloud Enterprise Intelligence** from a single-page vertical tab switcher into a **production-ready, multi-page, split-pane Enterprise Intelligence Web Application** anchored by `DESIGN.md`. The redesign eliminates full-page vertical scrolling during answer verification by pairing clean multi-route navigation with side-by-side cross-checking panes and real-time database swap readiness.

## 2. Observed Evidence & Decisions

| Input / Observation | Confidence | Architectural Decision |
| --- | --- | --- |
| User & peer critique: dashboard feels like a "basic single scrolling page" with difficult cross-checking | Observed | Split into 8 real URL routes (`/overview`, `/intelligence`, `/analytics`, `/analytics/sql-lab`, `/analytics/connectors`, `/knowledge`, `/quality`, `/governance`) + 3-pane desktop workbench on `/intelligence` |
| Earlier live UI iterations approved Warm Alabaster, Pine Obsidian, Sovereign Spruce & Burnished Brass palette + stock crash/grow mini-charts + focused turn pager | Observed | **Preserve** color system, stock-line drilldown, and turn pager verbatim inside the new layout |
| Vite production build warned about a single ~727 kB JS chunk | Observed | Introduce `React.lazy` + `Suspense` route code-splitting and modular views |
| Nginx config (`03_deploy/docker/nginx.conf`) already routes `/* -> /index.html` and `/api/ -> backend:8000` | Observed | Native History API URL router works cleanly across Vite dev, Cloudflare Tunnel, and Docker/Nginx |
| User plans to swap synthetic SQLite data with real-time enterprise DB data | Provided | Add dedicated **Data Connectors & Live Sync** page showing live health/dialect/tables, manual & periodic sync pulse, and `.env` swap path without changing UI components |
| Verified NVIDIA enterprise RAG architecture (NVIDIA AI Blueprint for RAG, NeMo Retriever, RAGAS, RBAC) via `search_web` | Observed | Map exact internal company personas (Engineering, Sales/RevOps, Supply Chain/Ops, Security & Governance) onto matching platform capabilities cleanly with zero fabricated claims |

## 3. Keep / Change / Do Not Copy

| Keep | Change | Do Not Copy |
| --- | --- | --- |
| Warm Alabaster (`#F7F5F0`), Pine Obsidian (`#121A17`), Sovereign Spruce (`#0E5A52`), Burnished Brass (`#C27829`) | Convert single-component `activeTab` switching into real bookmarkable URL routes (`/overview`, `/intelligence`, `/analytics/*`, `/knowledge`, `/quality`, `/governance`) | Proprietary trademarks, external logos, or unverified claims about NVIDIA deploying this specific repo |
| `SlidingBarChart` stock-style crash/growth drawer and `Focused` turn navigator | Move `[C1]`/`[SQL1]` provenance card, SQL chart/table, and LangGraph trace into a persistent **Right Cross-Check Inspector** alongside the answer | Giant SaaS marketing landing fluff before actual workspace productivity |
| Strictly allowlisted 5-table read-only SQL engine & AST validator | Separate **Analytics Studio** into `BI Dashboards`, `SQL Lab`, and `Live Connectors & Enterprise Fit` sub-pages | Heavy new npm state/router dependencies that risk offline install fragility |

## 4. Enterprise Persona & Company Fit Verification (Benchmark Case: NVIDIA-Scale Enterprise)

Grounded against NVIDIA's documented enterprise RAG architecture (*NVIDIA AI Blueprint for RAG*, *NeMo Retriever*, *RAGAS*, fine-grained RBAC):

| Enterprise Team / Role | Their Core Problem | How This Platform Matches Today | Gap / Future Production Scale Note (vs NVIDIA NIM/NeMo Stack) |
| --- | --- | --- | --- |
| **Sales & Revenue Operations** *(Account Executives, Deal Desk)* | Checking discount caps, SLA guarantees, and regional/product revenue trends side-by-side during live deals | `/intelligence` **Hybrid mode** + **3-Pane Cross-Check** (memos & contracts left/center, live `sales_orders` SQL chart/table right) + PDF/CSV export | Ready today via `.env` swap to live PostgreSQL CRM mirror; Salesforce/SAP webhooks can feed incremental ingestion |
| **Supply Chain & Finance Analysts** | Tracking multi-year spikes/crashes across regions/SKUs without writing raw SQL or risking accidental DB writes | `/analytics` **6-Year Stock Curves** + **Slide-Right Breakdown** + `/analytics/sql-lab` **Read-Only `SELECT` Engine** (`sqlglot` AST + row/time caps) | Ready for real-time PostgreSQL warehouse connection (`DATABASE_URL` + `aei_readonly` role); massive TB-scale tables would connect via read-replica / Snowflake adapter |
| **Engineering & Product Teams** | Finding architecture specs across DOCX/PDF/MD RFCs alongside SLA incident history without hallucinated API behavior | **Hybrid Dense + BM25 + RRF Retrieval** (`/knowledge` **Vault Inspector** with exact page/section chunks) | Uses lightweight `local_hash` / optional sentence-transformers or Gemini right now; GPU-cluster enterprises swap provider to NIM / `pgvector` HNSW index |
| **InfoSec, Compliance & AI Governance** *(CISO / Auditors)* | Proving zero fabricated citations, blocking SQL injection (`DROP`/`users`), enforcing RBAC, and tracking audit trails | `/quality` **14-Case Safety & RAG Scorecard** (`Zero-Fabrication`, `SQL Guardrails`, optional `RAGAS`/`DeepEval`) + `/governance` **Audit Ledger & RBAC** | Production multi-tenant SSO/OIDC & external OTel log shipping would layer cleanly onto existing JWT + `audit_logs` table |

## 5. P0 Quality Gate Checklist

- [x] `DESIGN.md` follows all 9 OpenDesign standard headings
- [x] Real URL routing with breadcrumb navigation, back/recovery custom `404` page, and skip-to-content accessibility
- [x] Cross-check split panes on `/intelligence`, `/analytics/sql-lab`, and `/knowledge` eliminate vertical scrolling hunt
- [x] Route-level `React.lazy` code splitting reduces initial JS bundle size
- [x] Live database status, manual sync refresh, and real-time DB swap guide integrated cleanly without leaking `.env` secrets
- [x] All automated checks (`ruff`, `mypy`, `pytest`, `tsc`, `vite build`, `eslint`, `vitest`) run and verified after implementation
