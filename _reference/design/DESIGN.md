# ApexCloud Enterprise Intelligence — Design System Schema (`DESIGN.md`)

## 1. Visual Theme & Atmosphere

Calm, archival, high-trust **Editorial Enterprise Workbench**. Designed for executive reading, source-by-source cross-checking, and read-only financial analytics—resembling an audit-grade briefing binder paired with precision instrumentation rather than a consumer chatbot or bloated single-column web form. Light editorial parchment surfaces eliminate glare during prolonged document verification; deep Pine Obsidian architectural framing anchors primary navigation and executed SQL code blocks.

## 2. Color

Single warm neutral scale paired with one primary institutional accent (Sovereign Spruce) and restrained semantic indicators:

- **Warm Canvas & Surfaces**
  - `--bg-canvas`: `#F7F5F0` (Warm Alabaster application backdrop)
  - `--bg-surface`: `#FFFFFF` (Primary content card / workbench pane)
  - `--bg-recessed`: `#FAF8F4` / `#F0EDE6` (Inset inspector cards, table headers, analytical inference zones)
  - `--border-stone`: `#E4DFD5` (1px hairline structural dividers; hover `#D8D2C5`)
- **Typographic Ink Scale (Warm Charcoal)**
  - `--ink-primary`: `#181A18` (Headings, metrics, active body)
  - `--ink-secondary`: `#57544D` (Subtitles, labels, descriptions)
  - `--ink-muted`: `#7D7970` (Timestamps, micro-captions, axis ticks)
- **Architectural Rail & Code Surfaces (Pine Obsidian)**
  - `--rail-bg`: `#121A17` (Left workspace rail, SQL console frame, user query pill)
  - `--rail-surface`: `#1B2622` (Hover state inside dark rail)
  - `--rail-border`: `#24322D` / `#2A3832` (Hairline internal rail dividers)
- **Primary & Editorial Data Accents**
  - `--accent-spruce`: `#0E5A52` (Primary CTAs, active nav, citation highlights; hover `#0A4640`)
  - `--accent-spruce-soft`: `#E6F2F0` with `#B8DDD7` border (Inline `[C1]`/`[SQL1]` citation chips, active selection)
  - **Chart Harmony**: `#0E5A52` (Sovereign Spruce), `#C27829` (Burnished Brass — regional comparisons & gap callouts), `#2E4765` (Archival Slate-Ink — product breakdown), `#2D6A4F` (Botanical Forest — SLA metrics)
  - **Stock Directional Encodings**: Rising `#15803D` (`#EBF5EE` tint), Declining/Crash `#DC2626` (`#FDF0EF` tint)
- **Semantic Grounding & Guardrails**
  - Grounded / Guard Active: `#EBF5EE` fill / `#BFE0CA` border / `#1E5631` ink
  - Partially Grounded / Warning: `#FDF8EE` fill / `#EAD6B0` border / `#854D0E` ink
  - Policy Refused / Security Block: `#FDF0EF` fill / `#F2C4C0` border / `#991B1B` ink

## 3. Typography

- **Primary UI & Editorial Sans**: `Plus Jakarta Sans`, `system-ui`, `-apple-system`, sans-serif.
- **Metrics, Timings, SQL, IDs**: `JetBrains Mono`, monospace (`font-variant-numeric: tabular-nums` mandatory on all numeric metrics, counts, currencies, and latencies).
- **Scale & Hierarchy**:
  - Page Header Title: `17px–20px` Bold (`-0.015em` tracking), sentence case
  - Card / Panel Title: `14px` Bold (`#181A18`)
  - KPI Stat Value: `20px–24px` Bold Mono (`tabular-nums`, `-0.02em`)
  - Body Prose: `13.5px–14px` Regular, `1.65` line height, max measure `~68ch` inside reader panes
  - Micro-labels / Section Tags: `11px` SemiBold, `0.06em` uppercase tracking

## 4. Spacing & Grid

- Viewport-anchored desktop app shell (`h-dvh` on `lg+` with independent scrollable panes; `min-h-dvh` on mobile/tablet) so primary analytical workflows never collapse into an endless vertical scroll.
- Outer workspace gutters: `16px–20px` (`p-4` to `p-5`), internal card padding `16px–20px`, pane divider gaps `12px–16px`.
- Standardized z-index tiers: base panes `z-0`, sticky pane headers `z-10`, tooltips/popovers `z-20`, dropdown pickers `z-30`, global command palette / mobile drawer `z-50`.

## 5. Layout & Composition

Multi-page URL-routed enterprise application (`window.history` + `React.lazy` code splitting) organized by task rather than single-page stacking:

1. **Workspace Shell (`AppShell`)**: Fixed Pine Obsidian sidebar (`240px`) + Top Command Header (`Breadcrumb` + `Live Sync Status` + `Ctrl+K Quick Jump` + `User Role Badge`) + `<main id="main-content">`.
2. **`/overview` — Executive Command Hub**: Asymmetric bento viewport (`12-col` grid): 4 top headline KPIs, `7-col` 6-year financial trajectory (`FY2021–FY2026`), `5-col` Cross-Check Launchpad (recent verified threads, SLA exception feed, Enterprise Persona Fit card).
3. **`/intelligence` — 3-Pane Split Cross-Check Workbench** (Zero-scroll verification):
   - Left Rail (`232px`, collapsible): `+ New Analysis` + Recent Threads
   - Center Stage (`flex-1`): Mode selector (`Auto Agent`, `Documents`, `Analytics SQL`, `Hybrid` + inline explainer) + Question Composer + Paginated Query Navigator (`Question X of N`, `Jump`, `Focused | Timeline`) + Grounded Answer
   - Right Cross-Check Inspector (`380px–420px` on desktop `xl`, slide-over drawer below `xl`): Synchronized tabs **`Sources (N)`**, **`Data & Visual`**, **`Agent Trace`** so clicking any `[C1]` / `[SQL1]` opens proof immediately beside the answer without scrolling.
4. **`/analytics` — Multi-Tab Analytics Studio**:
   - `/analytics` (**BI Dashboards**): 6 KPIs + 2x2 interactive grid (`6Y Quarterly | Yearly` stock line + 3 click-to-slide breakdown charts)
   - `/analytics/sql-lab` (**SQL Workbench**): Master-detail split (`Allowlisted Schema Tree Left` | `Natural Language & AST-Validated SELECT Runner Right`)
   - `/analytics/connectors` (**Real-Time Data & Enterprise Fit**): Live DB dialect telemetry, manual/auto sync status, `.env` PostgreSQL/`pgvector` hot-swap readiness guide, and role-to-feature matrix.
5. **`/knowledge` — Knowledge Vault (Master-Detail Split)**: Upload dock + searchable document table on the left (`5 cols`); live indexed chunks, page/sheet provenance, and excerpt inspector on the right (`7 cols`).
6. **`/quality` — AI Quality & Safety Benchmarks**: Plain-English accuracy & security scorecard + 14-case filterable audit table + optional evaluator badges.
7. **`/governance` — RBAC & Immutable Audit Ledger** *(Admin)*: Tabbed Role Directory and Audit Trail with action filtering.
8. **`/login` & `/404`**: Split editorial portal sign-in with role quick-profiles and branded 404 route recovery.

## 6. Components

- **Citation Chips**: Inline buttons (`#E6F2F0` fill, `#0E5A52` text, `#B8DDD7` border) supporting both single (`[C1]`) and grouped tags (`[C2, C3]`) that synchronize directly with the Right Verification Inspector.
- **SlidingBarChart + StockMiniLine**: Touching a bar highlights *only* that bar (no full-column grey overlay); clicking slides adjacent bars horizontally to reveal a strictly height-bounded SVG stock crash/growth curve (`#15803D` rise / `#DC2626` dip).
- **Double-Bezel Composer (`bezel-shell` / `bezel-core`)**: Outer `#EFECE4` recessed housing with crisp inner `#FFFFFF` query input dock.
- **Command Palette (`Ctrl+K`)**: Keyboard-first modal launcher to jump routes, recent analysis threads, or indexed documents instantaneously.

## 7. Motion & Interaction

- Restraint over spectacle: explicit property transitions (`transition-[background-color,color,border-color,transform] duration-150 ease-out`)—never `transition-all`.
- Tactile button press feedback (`active:scale-[0.98]`), keyboard `focus-visible:ring-2 focus-visible:ring-[#0E5A52]`, and global `@media (prefers-reduced-motion: reduce)` override.
- Route transitions load via `React.lazy` with layout-matched skeleton loaders.

## 8. Voice & Brand

- **Brand Identity**: **ApexCloud AI — Enterprise Intelligence** (strictly corporate across all live UI and PDF/CSV exports; academic attribution kept solely in repository docs/README).
- **Copy Discipline**: Active voice, sentence-case headings, explicit honesty when evidence is partial or missing, clear `(Sample FY2021–FY2026)` badges distinguishing demo tables from future live database connections.

## 9. Anti-patterns

- **Single-page endless vertical scroll**: Never stack Answer + Chart + Table + Sources + Trace + Document Lists in one unbounded scroll stream when side-by-side inspection is possible.
- **Purple-blue AI gradients, neon glassmorphism, or `#000000` pure black**.
- **Mixing warm and cool gray families** (strictly warm alabaster/stone neutrals throughout).
- **Monolithic single-bundle JS output** (split routes with `React.lazy`).
- **Exposing secrets, full database paths/credentials, or academic batch strings inside the Web UI**.
