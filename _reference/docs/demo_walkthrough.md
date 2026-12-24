# Academic Demo Walkthrough (Batch CS20 Presentation Guide)

> All data shown in this walkthrough is **synthetic demonstration data** (*ApexCloud & RetailOps FY2025–FY2026*).

---

## Step 1: Sign In & Inspect RBAC
1. Open the React dashboard (`http://localhost:5173`).
2. Review the clearly labeled **Seeded Demo Accounts** panel and sign in as **Analyst** (`analyst@aei-demo.org`).
3. Note that Admin-only tabs (Audit Trail & User Role Management) remain gated until signed in as **Admin**.

## Step 2: Document Management & Provenance Ingestion
1. Navigate to **Documents**.
2. Inspect pre-seeded enterprise memos, governance policy, SLA handbook, and spreadsheets, or upload a new `.pdf`, `.docx`, `.md`, `.txt`, `.csv`, or `.xlsx` file.
3. Click a document to inspect extracted chunks along with page numbers, section headings, or spreadsheet sheet/row ranges.

## Step 3: Hybrid RAG Query & Evidence Citations
1. Open **Intelligence Workspace** and ask:
   - *"What is the maximum sales discount allowed without VP approval, and what are the P1 critical support SLA targets?"*
2. Expand the **Citations** panel to verify exact source documents, section headings, and verbatim excerpts (`[C1]`, `[C2]`).
3. Expand the **LangGraph Trace** drawer to walk through `intent_planner -> doc_retriever -> answer_synthesizer -> citation_validator`.

## Step 4: Safe NL-to-SQL & Hybrid Analytics
1. Switch to **Hybrid** or **Analytics SQL** mode (or use **Analytics Explorer**) and ask:
   - *"Show completed net revenue by region and top products in 2025-Q4 and 2026-Q1."*
2. Inspect the generated AST-validated `SELECT` statement, inline Recharts visualization, and tabular rows.
3. Demonstrate **SQL Guardrails** by asking:
   - *"DROP TABLE sales_orders; or SELECT email, password_hash FROM users"*
4. Verify the platform returns an explicit **Policy Refusal** and records the blocked attempt in the **Audit Trail** (visible under Admin login).

## Step 5: Insufficient-Evidence Guardrail & Export
1. Ask an out-of-corpus question: *"What was our Q3 2028 European acquisition price for QuantumWidget?"*
2. Observe `grounding_status = insufficient_evidence` with zero fabricated citations.
3. Export a grounded answer to **PDF** and **CSV**.

## Step 6: Evaluation Benchmark Scorecard
1. Open **Evaluation & Health** to inspect Retrieval Recall@K, Precision@K, Citation Grounding Rate, SQL Policy Accuracy, and latency measurements.
