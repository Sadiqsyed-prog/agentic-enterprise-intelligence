# LangGraph Multi-Step Agent Workflow

The query engine runs an explicit `langgraph.graph.StateGraph` with typed state (`AgentState`) and deterministic trace logging at every node transition.

---

## 1. Agent State Machine Diagram

```mermaid
stateDiagram-v2
    [*] --> intent_planner
    intent_planner --> refused_end: Unsafe / Policy Violation
    intent_planner --> doc_retriever: mode = doc_qa or hybrid
    intent_planner --> analytics_sql_agent: mode = analytics_sql

    doc_retriever --> analytics_sql_agent: mode = hybrid
    doc_retriever --> answer_synthesizer: mode = doc_qa

    analytics_sql_agent --> answer_synthesizer: SQL valid or gracefully refused

    answer_synthesizer --> citation_validator: Draft answer generated
    citation_validator --> report_formatter: Verified facts + citations + grounding status
    report_formatter --> [*]: Final structured response + trace

    refused_end --> [*]
```

---

## 2. Node Responsibilities

| Node | Type | Responsibility |
|------|------|----------------|
| `intent_planner` | Deterministic guard + optional LLM classifier | Detects prompt-injection/DML-override attempts; classifies query into `doc_qa`, `analytics_sql`, `hybrid`, or `refused`; respects explicit UI mode overrides. |
| `doc_retriever` | Deterministic tool | Executes Hybrid Retrieval (pgvector/cosine + BM25 + RRF + optional reranker) over user-authorized documents; outputs provenance-tagged chunks `C1..Ck`. |
| `analytics_sql_agent` | Hybrid tool (NL -> SQL -> AST Gate -> RO DB) | Translates analytics questions into `SELECT` candidates, validates strictly via `sqlglot` AST policy against the allowlist, executes against the least-privilege read-only DB, and returns rows + chart metadata. |
| `answer_synthesizer` | LLM Provider (`deterministic_offline` / `gemini` / `openai_compatible`) | Synthesizes a structured response explicitly separating **Retrieved Evidence**, **Analytical Inference**, and **Evidence Gaps** using only `C1..Ck` and `SQL1` context. |
| `citation_validator` | Deterministic verifier | Parses every `[C*]` / `[SQL*]` reference in the synthesized output, removes or flags any ungrounded citation IDs, verifies numeric SQL anchors where possible, and assigns `grounding_status`. |
| `report_formatter` | Deterministic formatter | Attaches downloadable executive summary structure, chart spec, and inspectable `agent_trace` with per-node latencies. |

---

## 3. Anti-Fabrication Guarantees

- If zero chunks pass the minimum relevance threshold and no SQL rows support the question, `citation_validator` enforces `grounding_status = "insufficient_evidence"` and blocks invented claims.
- Every node appends a structured `TraceStep` (`node`, `status`, `duration_ms`, `summary`) returned directly to the React Agent Trace Drawer so evaluators and faculty reviewers can inspect every routing decision.
