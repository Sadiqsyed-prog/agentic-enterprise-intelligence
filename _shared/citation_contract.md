# Shared Contract: Evidence Citation & Anti-Fabrication Policy

## 1. Grounding Status Values
Every assistant response MUST declare exactly one `grounding_status`:
- `grounded`: All factual claims map to verified retrieved chunks or verified SQL query outputs.
- `partially_grounded`: Some requested aspects are supported by evidence while remaining gaps are explicitly disclosed.
- `insufficient_evidence`: Retrieved documents and structured tables do not contain enough evidence to answer safely; no speculative facts presented as retrieved truth.
- `refused`: Query violated security policy (e.g., unsafe SQL injection, unauthorized schema access, prompt-injection override).

## 2. Citation Object Schema
Each citation attached to a response includes:
- `citation_id`: Stable reference token (`C1`, `C2`, ... or `SQL1`)
- `source_type`: `"document"` or `"sql_analytics"`
- `document_id` / `document_name` (for document chunks)
- `page_number` (integer or null)
- `section_heading` (string or null)
- `sheet_name` / `row_range` (for tabular documents)
- `chunk_id` (verified database ID)
- `table_names` / `executed_sql` / `row_count` (for SQL results)
- `excerpt`: Verbatim short snippet from the retrieved source

## 3. Deterministic Validation Rules
1. Any inline citation marker `[C1]`, `[S1]`, etc. appearing in synthesized text MUST exist in the verified retrieval/SQL evidence set from the current LangGraph run.
2. Unverified or hallucinated citation markers are stripped/flagged by `citation_validator` before returning the response.
3. Responses render distinct sections:
   - **Retrieved Evidence** (facts directly anchored to verified citations)
   - **Analytical Inference** (clearly labeled interpretation/synthesis derived from retrieved evidence)
   - **Evidence Gaps / Limitations** (present whenever evidence is partial or missing)
