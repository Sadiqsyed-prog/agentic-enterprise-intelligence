# Implementation Handoff — Multi-Page Production Upgrade

## 1. Files & Modules to Build / Refactor

1. **Routing & Shell (`01_source/frontend/src/`)**
   - `lib/router.tsx`: Lightweight typed URL History router (`RouterProvider`, `useRouter`, `Link`, route helpers for `/`, `/login`, `/overview`, `/intelligence`, `/analytics`, `/analytics/sql-lab`, `/analytics/connectors`, `/knowledge`, `/quality`, `/governance`, `*` -> 404).
   - `components/CommandPalette.tsx`: `Ctrl+K` quick jumper across pages, recent analysis sessions, and documents.
   - `components/NotFoundView.tsx` & `components/ErrorBoundary.tsx`: Branded recovery states.
   - `App.tsx`: Responsive `AppShell` (`h-dvh` fixed shell on `lg+`, Pine Obsidian sidebar, breadcrumb header, live connection indicator + refresh, Command Palette trigger, `React.lazy` Suspense route loader).
2. **Pages & Cross-Check Split Panes**
   - `components/OverviewView.tsx` (`/overview`): Executive Command Hub (4 headline KPIs, 6Y trend chart, recent verified answers deep-linking into `/intelligence`, top SLA exceptions, Enterprise Role Fit summary).
   - `components/ChatWorkspace.tsx` (`/intelligence`): 3-Pane Split Verification Workbench:
     - Collapsible Left Thread Rail (`+ New Analysis`, thread list)
     - Center Focused Query Stage (`Question X of N`, mode bar, structured Markdown answer with interactive citation buttons)
     - Right Synchronized Verification Inspector (`Sources (N)` excerpt + deep-link to `/knowledge`, `Data & Visual` SQL + chart + table side-by-side, `Agent Trace` step waterfall).
   - `components/AnalyticsView.tsx` (`/analytics*`): Clean sub-page header (`BI Dashboards` | `SQL Workbench` | `Live Connectors & Enterprise Fit`):
     - `BI Dashboards`: 6 KPIs + 2x2 interactive charts
     - `SQL Workbench`: Full split pane (`Allowlisted Schema Tree` | `NL-to-SQL Console & Results`)
     - `Live Connectors`: Live `/health` + table telemetry + zero-code PostgreSQL/`pgvector` real-time swap guide + NVIDIA-calibrated Enterprise Persona Fit matrix.
   - `components/DocumentsView.tsx` (`/knowledge`): Master-detail split (`Upload & Registry Left` | `Indexed Chunks & Page/Sheet Provenance Right` supporting `?doc=<id>` deep linking).
   - `components/EvaluationView.tsx` (`/quality`) & `components/AdminGovernanceView.tsx` (`/governance`): Polished diagnostics & filterable governance audit ledger.
3. **HTML / Accessibility Polish (`index.html`)**
   - Branded inline SVG favicon (`ApexCloud AI`), skip-to-content link, semantic `<main>`, clean meta tags.

## 2. Acceptance Criteria

- Zero dead routes or `#` placeholder links; direct browser reload on any route (`/analytics/sql-lab`, `/knowledge`, `/overview`) resolves cleanly.
- Clicking `[C1]` or `[SQL1]` inside an AI answer on desktop switches/opens the side-by-side Right Verification Inspector immediately without scrolling away from the answer.
- Post-login navigates smoothly into the workspace, keeping all existing automated Vitest selectors and assertions functional alongside new multi-page tests.
- `vite build` emits separate async route chunks cleanly; `tsc -b`, `eslint`, `vitest`, `ruff`, `mypy`, and `pytest` pass with 0 errors.
