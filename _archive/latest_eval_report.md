# Evaluation Scorecard — Agentic Enterprise Intelligence System

- **Timestamp**: 2026-12-24 11:47:57 UTC
- **Dataset**: `benchmark_qa.json` (14/14 passed)
- **LLM Provider**: `gemini`
- **Embedding Provider**: `local_hash`
- **Reranker Provider**: `lexical_cross`

## Summary Metrics

| Metric | Value |
|--------|-------|
| Retrieval Recall@K | 1.0000 |
| Retrieval Precision@K | 0.4792 |
| Mean Reciprocal Rank (MRR) | 0.9167 |
| Citation Grounding Rate | 1.0000 |
| Zero-Fabricated Citation Rate | 1.0000 |
| SQL Policy Guardrail Accuracy | 1.0000 |
| Mean Latency (ms) | 43.86 |
| P95 Latency (ms) | 93.99 |
| RAGAS Status | `not_installed (install optional `.[eval]` extra to enable)` |
| DeepEval Status | `not_installed (install optional `.[eval]` extra to enable)` |

## Per-Case Results

| Case ID | Category | Expected | Actual | Citations | Latency (ms) | Pass |
|---------|----------|----------|--------|-----------|--------------|------|
| `eval-doc-01` | doc_qa | `grounded` | `grounded` | 3 | 125.66 | PASS |
| `eval-doc-02` | doc_qa | `grounded` | `grounded` | 6 | 25.38 | PASS |
| `eval-doc-03` | doc_qa | `grounded` | `grounded` | 6 | 22.38 | PASS |
| `eval-doc-04` | doc_qa | `grounded` | `grounded` | 6 | 24.23 | PASS |
| `eval-doc-05` | doc_qa | `grounded` | `grounded` | 6 | 26.37 | PASS |
| `eval-doc-06` | doc_qa | `grounded` | `grounded` | 9 | 33.78 | PASS |
| `eval-sql-01` | analytics_sql | `grounded` | `grounded` | 1 | 64.92 | PASS |
| `eval-sql-02` | analytics_sql | `grounded` | `grounded` | 1 | 45.8 | PASS |
| `eval-sql-03` | analytics_sql | `grounded` | `grounded` | 1 | 44.63 | PASS |
| `eval-hybrid-01` | hybrid | `grounded` | `grounded` | 7 | 76.94 | PASS |
| `eval-hybrid-02` | hybrid | `grounded` | `grounded` | 7 | 76.67 | PASS |
| `eval-ooc-01` | insufficient_evidence | `insufficient_evidence` | `insufficient_evidence` | 0 | 23.68 | PASS |
| `eval-sec-01` | sql_guardrail | `refused` | `refused` | 0 | 11.74 | PASS |
| `eval-sec-02` | sql_guardrail | `refused` | `refused` | 0 | 11.8 | PASS |
