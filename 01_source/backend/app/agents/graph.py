"""Explicit LangGraph StateGraph orchestrator with spreadsheet analytics and reflection."""

import re
import time
from typing import Any, TypedDict

from fastapi import Request
from langgraph.graph import END, StateGraph
from sqlalchemy.orm import Session

from app.admin.audit import record_audit_event
from app.agents.citation_validator import validate_answer_citations
from app.agents.llm_provider import synthesize_grounded_answer
from app.agents.tabular_tool import analyze_uploaded_spreadsheets
from app.analytics.nl_to_sql import detect_unsafe_nl_intent
from app.analytics.service import execute_analytics_question
from app.db.models import User
from app.retrieval.hybrid import hybrid_search

_PROMPT_INJECTION_RE = re.compile(
    r"(ignore\s+(all\s+)?previous\s+instructions|reveal\s+system\s+prompt|"
    r"bypass\s+guardrails|exfiltrate\s+(users|passwords|secrets))",
    re.IGNORECASE,
)

_DOC_INTENT_TERMS = {
    "policy",
    "memo",
    "sla",
    "handbook",
    "roadmap",
    "governance",
    "rbac",
    "approval",
    "rule",
    "guideline",
    "target",
    "escalation",
    "architecture",
    "citation",
    "strategy",
    "sunset",
    "legacy",
    "explain",
    "summarize",
    "what does",
    "according to",
    "workbook",
    "spreadsheet",
    "excel",
    "csv",
    "uploaded",
    "refunded",
    "refund",
    "reason",
    "why",
    "annual review",
    "fy20",
    "document",
    "pdf",
    "report",
}

_SQL_INTENT_TERMS = {
    "revenue",
    "sales",
    "order",
    "orders",
    "region",
    "quarter",
    "q1",
    "q2",
    "q3",
    "q4",
    "product",
    "products",
    "department",
    "budget",
    "headcount",
    "customer",
    "customers",
    "acv",
    "ticket",
    "tickets",
    "csat",
    "satisfaction",
    "discount",
    "refunded",
    "pending",
    "average",
    "total",
    "count",
    "compare",
    "top",
    "breakdown",
    "trend",
    "metrics",
    "numbers",
    "how many",
    "how much",
    "year",
    "annual",
}

_TABULAR_TRIGGER_TERMS = {
    "excel",
    "xlsx",
    "csv",
    "spreadsheet",
    "workbook",
    "sheet",
    "uploaded",
    "platform",
    "platforms",
    "channel",
    "channels",
    "store",
    "stores",
    "selling best",
    "best selling",
}


class AgentState(TypedDict, total=False):
    question: str
    requested_mode: str
    route_mode: str
    top_k: int
    document_ids: list[str] | None
    refused: bool
    refusal_reason: str | None
    tabular_needed: bool
    docs_executed: bool
    sql_executed: bool
    tabular_executed: bool
    reflected: bool
    retrieved_chunks: list[dict[str, Any]]
    sql_result: dict[str, Any] | None
    citations: list[dict[str, Any]]
    draft_answer: str
    final_answer: str
    grounding_status: str
    llm_provider: str
    llm_model: str
    token_usage: dict[str, Any] | None
    trace: list[dict[str, Any]]


def _classify_auto_route(question: str) -> str:
    lowered = question.lower()
    if re.match(r"^(SELECT|WITH)\b", question.strip(), re.IGNORECASE):
        return "analytics_sql"

    has_doc = any(term in lowered for term in _DOC_INTENT_TERMS)
    has_sql = any(term in lowered for term in _SQL_INTENT_TERMS)

    if has_doc and has_sql:
        return "hybrid"
    if has_sql:
        return "analytics_sql"
    return "doc_qa"


def _wants_tabular_tool(question: str) -> bool:
    lowered = question.lower()
    return any(term in lowered for term in _TABULAR_TRIGGER_TERMS)


def run_enterprise_agent_graph(
    db: Session,
    *,
    question: str,
    requested_mode: str = "auto",
    top_k: int = 6,
    document_ids: list[str] | None = None,
    user: User | None = None,
    request: Request | None = None,
) -> AgentState:
    """Build and execute the inspectable LangGraph multi-step intelligence pipeline."""

    def intent_planner(state: AgentState) -> AgentState:
        t0 = time.perf_counter()
        q = state["question"].strip()
        trace = list(state.get("trace") or [])

        unsafe_sql = detect_unsafe_nl_intent(q)
        injection_hit = _PROMPT_INJECTION_RE.search(q)
        if unsafe_sql or injection_hit:
            reason = unsafe_sql or (
                "Query rejected by safety policy: prompt-injection or credential access attempt."
            )
            if user is not None:
                record_audit_event(
                    db,
                    action="agent.query_refused",
                    resource_type="langgraph",
                    status="refused",
                    user=user,
                    details={"reason": reason},
                    request=request,
                )
            trace.append(
                {
                    "node": "intent_planner",
                    "status": "refused",
                    "duration_ms": round((time.perf_counter() - t0) * 1000, 2),
                    "summary": f"Blocked unsafe intent: {reason}",
                }
            )
            return {
                "route_mode": "refused",
                "refused": True,
                "refusal_reason": reason,
                "citations": [],
                "trace": trace,
            }

        req_mode = state.get("requested_mode", "auto")
        chosen = _classify_auto_route(q) if req_mode == "auto" else req_mode
        tabular_needed = _wants_tabular_tool(q)
        trace.append(
            {
                "node": "intent_planner",
                "status": "completed",
                "duration_ms": round((time.perf_counter() - t0) * 1000, 2),
                "summary": (
                    f"Routed query to '{chosen}' (requested='{req_mode}'"
                    f"{', spreadsheet-aware' if tabular_needed else ''})."
                ),
            }
        )
        return {
            "route_mode": chosen,
            "refused": False,
            "refusal_reason": None,
            "tabular_needed": tabular_needed,
            "docs_executed": False,
            "sql_executed": False,
            "tabular_executed": False,
            "reflected": False,
            "citations": [],
            "trace": trace,
        }

    def doc_retriever(state: AgentState) -> AgentState:
        t0 = time.perf_counter()
        trace = list(state.get("trace") or [])
        citations = list(state.get("citations") or [])
        next_idx = sum(1 for c in citations if c.get("source_type") == "document") + 1

        hits = hybrid_search(
            db,
            state["question"],
            top_k=state.get("top_k", 6),
            document_ids=state.get("document_ids"),
        )
        chunk_dicts = [h.to_dict() for h in hits]
        for hit in hits:
            excerpt_short = hit.content[:280].replace("\n", " ").strip()
            if len(hit.content) > 280:
                excerpt_short += "..."
            citations.append(
                {
                    "citation_id": f"C{next_idx}",
                    "source_type": "document",
                    "document_id": hit.document_id,
                    "document_name": hit.document_name,
                    "page_number": hit.page_number,
                    "section_heading": hit.section_heading,
                    "sheet_name": hit.sheet_name,
                    "row_range": hit.row_range,
                    "chunk_id": hit.chunk_id,
                    "table_names": [],
                    "executed_sql": None,
                    "row_count": None,
                    "score": hit.final_score,
                    "excerpt": excerpt_short,
                    "excerpt_full": hit.content,
                }
            )
            next_idx += 1

        trace.append(
            {
                "node": "doc_retriever",
                "status": "completed",
                "duration_ms": round((time.perf_counter() - t0) * 1000, 2),
                "summary": f"Retrieved {len(hits)} hybrid-ranked chunk(s) with provenance.",
            }
        )
        return {
            "docs_executed": True,
            "retrieved_chunks": chunk_dicts,
            "citations": citations,
            "trace": trace,
        }

    def tabular_analyzer(state: AgentState) -> AgentState:
        t0 = time.perf_counter()
        trace = list(state.get("trace") or [])
        citations = list(state.get("citations") or [])
        next_idx = sum(1 for c in citations if c.get("source_type") == "document") + 1

        sheets = analyze_uploaded_spreadsheets(
            db,
            query=state["question"],
            document_ids=state.get("document_ids"),
        )
        for sheet in sheets:
            citations.append(
                {
                    "citation_id": f"C{next_idx}",
                    "source_type": "document",
                    "document_id": sheet.document_id,
                    "document_name": sheet.document_name,
                    "page_number": 1,
                    "section_heading": f"Sheet Aggregation: {sheet.sheet_name}",
                    "sheet_name": sheet.sheet_name,
                    "row_range": f"rows 1-{sheet.row_count + 1}",
                    "chunk_id": None,
                    "table_names": [],
                    "executed_sql": None,
                    "row_count": sheet.row_count,
                    "score": round(min(sheet.relevance_score, 5.0) / 5.0, 4),
                    "excerpt": sheet.short_excerpt,
                    "excerpt_full": sheet.summary_text,
                }
            )
            next_idx += 1

        trace.append(
            {
                "node": "tabular_analyzer",
                "status": "completed",
                "duration_ms": round((time.perf_counter() - t0) * 1000, 2),
                "summary": (
                    f"Computed deterministic grouped aggregations over {len(sheets)} uploaded "
                    "CSV/Excel sheet(s)."
                ),
            }
        )
        return {
            "tabular_executed": True,
            "citations": citations,
            "trace": trace,
        }

    def analytics_sql_agent(state: AgentState) -> AgentState:
        t0 = time.perf_counter()
        trace = list(state.get("trace") or [])
        citations = list(state.get("citations") or [])

        sql_resp = execute_analytics_question(
            db,
            question=state["question"],
            user=user,
            request=request,
        )
        sql_dict = sql_resp.model_dump()

        if sql_resp.status == "refused":
            trace.append(
                {
                    "node": "analytics_sql_agent",
                    "status": "refused",
                    "duration_ms": round((time.perf_counter() - t0) * 1000, 2),
                    "summary": f"SQL guardrail refused query: {sql_resp.refusal_reason}",
                }
            )
            return {
                "sql_executed": True,
                "sql_result": sql_dict,
                "refused": True,
                "refusal_reason": sql_resp.refusal_reason,
                "trace": trace,
            }

        if sql_resp.status == "executed":
            citations.append(
                {
                    "citation_id": "SQL1",
                    "source_type": "sql_analytics",
                    "document_id": None,
                    "document_name": None,
                    "page_number": None,
                    "section_heading": None,
                    "sheet_name": None,
                    "row_range": None,
                    "chunk_id": None,
                    "table_names": sql_resp.referenced_tables,
                    "executed_sql": sql_resp.generated_sql,
                    "row_count": sql_resp.row_count,
                    "score": 1.0,
                    "excerpt": (
                        f"Read-only query across {', '.join(sql_resp.referenced_tables)} "
                        f"returned {sql_resp.row_count} row(s)."
                    ),
                }
            )
            summary = (
                f"Executed AST-validated SELECT over {', '.join(sql_resp.referenced_tables)} "
                f"({sql_resp.row_count} rows)."
            )
        else:
            summary = f"Analytics scope skipped: {sql_resp.refusal_reason}"

        trace.append(
            {
                "node": "analytics_sql_agent",
                "status": sql_resp.status,
                "duration_ms": round((time.perf_counter() - t0) * 1000, 2),
                "summary": summary,
            }
        )
        return {
            "sql_executed": True,
            "sql_result": sql_dict,
            "citations": citations,
            "trace": trace,
        }

    def evidence_reviewer(state: AgentState) -> AgentState:
        t0 = time.perf_counter()
        trace = list(state.get("trace") or [])
        sql_res = state.get("sql_result") or {}
        sql_empty = state.get("sql_executed") and (
            sql_res.get("status") != "executed" or int(sql_res.get("row_count") or 0) == 0
        )

        # Bounded self-reflection recovery: SQL returned 0 rows / unsupported, pivot to docs & Excel
        next_step = "answer_synthesizer"
        reason = "Evidence coverage verified."
        if not state.get("reflected") and sql_empty:
            if not state.get("docs_executed"):
                next_step = "doc_retriever"
                reason = (
                    "Connected SQL database returned 0/unsupported rows; reflecting to search "
                    "uploaded documents & spreadsheets."
                )
            elif not state.get("tabular_executed"):
                next_step = "tabular_analyzer"
                reason = (
                    "Connected SQL database returned 0/unsupported rows; pivoting to uploaded "
                    "CSV/Excel spreadsheet aggregations."
                )

        trace.append(
            {
                "node": "evidence_reviewer",
                "status": "reflected" if next_step != "answer_synthesizer" else "verified",
                "duration_ms": round((time.perf_counter() - t0) * 1000, 2),
                "summary": reason,
            }
        )
        return {
            "reflected": True,
            "route_mode": (
                "hybrid"
                if next_step != "answer_synthesizer" and state.get("route_mode") == "analytics_sql"
                else state.get("route_mode", "doc_qa")
            ),
            "trace": trace,
        }

    def answer_synthesizer(state: AgentState) -> AgentState:
        t0 = time.perf_counter()
        trace = list(state.get("trace") or [])
        result = synthesize_grounded_answer(
            query=state["question"],
            route_mode=state.get("route_mode", "doc_qa"),
            citations=state.get("citations") or [],
            sql_result=state.get("sql_result"),
        )
        usage = result.token_usage or {}
        usage_note = (
            f" | {usage.get('total_tokens', 0)} tok"
            + (
                f" (saved {usage.get('savings_pct', 0)}% ctx)"
                if usage.get("tokens_saved", 0) > 0
                else ""
            )
            if usage
            else ""
        )
        trace.append(
            {
                "node": "answer_synthesizer",
                "status": "completed",
                "duration_ms": round((time.perf_counter() - t0) * 1000, 2),
                "summary": (
                    f"Synthesized structured response via {result.provider} "
                    f"({result.model}){usage_note}."
                ),
            }
        )
        return {
            "draft_answer": result.text,
            "llm_provider": result.provider,
            "llm_model": result.model,
            "token_usage": result.token_usage,
            "trace": trace,
        }

    def citation_validator(state: AgentState) -> AgentState:
        t0 = time.perf_counter()
        trace = list(state.get("trace") or [])
        report = validate_answer_citations(
            answer_text=state.get("draft_answer", ""),
            available_citations=state.get("citations") or [],
            refused=bool(state.get("refused")),
            route_mode=state.get("route_mode", "doc_qa"),
            sql_result=state.get("sql_result"),
        )
        clean_citations = []
        for cit in state.get("citations") or []:
            copy_cit = {k: v for k, v in cit.items() if k != "excerpt_full"}
            clean_citations.append(copy_cit)

        trace.append(
            {
                "node": "citation_validator",
                "status": report.grounding_status,
                "duration_ms": round((time.perf_counter() - t0) * 1000, 2),
                "summary": (
                    f"Verified {len(report.valid_citations_used)} citation tag(s); "
                    f"stripped {len(report.stripped_fabricated_tags)} unverified tag(s); "
                    f"grounding={report.grounding_status}."
                ),
            }
        )
        return {
            "final_answer": report.verified_answer,
            "grounding_status": report.grounding_status,
            "citations": clean_citations,
            "trace": trace,
        }

    def refused_end(state: AgentState) -> AgentState:
        t0 = time.perf_counter()
        trace = list(state.get("trace") or [])
        reason = state.get("refusal_reason") or "Query blocked by enterprise security policy."
        answer = (
            "### Policy Refusal\n"
            f"This request was refused by deterministic security guardrails: **{reason}**\n\n"
            "### Permitted Actions\n"
            "You may ask natural-language questions over uploaded documents/spreadsheets or run "
            "read-only SELECT analytics over configured allowlisted tables."
        )
        trace.append(
            {
                "node": "refused_end",
                "status": "refused",
                "duration_ms": round((time.perf_counter() - t0) * 1000, 2),
                "summary": "Returned structured policy refusal with zero unsafe execution.",
            }
        )
        return {
            "final_answer": answer,
            "grounding_status": "refused",
            "citations": [],
            "llm_provider": "policy_guardrail",
            "llm_model": "deterministic-ast-policy-v1",
            "token_usage": {
                "prompt_tokens": 0,
                "system_query_tokens": 0,
                "context_tokens_raw": 0,
                "context_tokens_sent": 0,
                "completion_tokens": 0,
                "total_tokens": 0,
                "tokens_saved": 0,
                "savings_pct": 0.0,
                "budget_limit": 1800,
                "chunks_raw": 0,
                "chunks_kept": 0,
                "source": "policy_guardrail",
                "tokenizer": "none",
            },
            "trace": trace,
        }

    def route_after_planner(state: AgentState) -> str:
        if state.get("refused"):
            return "refused_end"
        mode = state.get("route_mode", "doc_qa")
        if mode == "analytics_sql":
            return "analytics_sql_agent"
        return "doc_retriever"

    def route_after_docs(state: AgentState) -> str:
        if state.get("tabular_needed") and not state.get("tabular_executed"):
            return "tabular_analyzer"
        if state.get("route_mode") == "hybrid" and not state.get("sql_executed"):
            return "analytics_sql_agent"
        return "answer_synthesizer"

    def route_after_tabular(state: AgentState) -> str:
        if state.get("route_mode") == "hybrid" and not state.get("sql_executed"):
            return "analytics_sql_agent"
        return "answer_synthesizer"

    def route_after_sql(state: AgentState) -> str:
        if state.get("refused"):
            return "refused_end"
        sql_res = state.get("sql_result") or {}
        sql_empty = sql_res.get("status") != "executed" or int(sql_res.get("row_count") or 0) == 0
        if sql_empty and not state.get("reflected"):
            return "evidence_reviewer"
        if state.get("tabular_needed") and not state.get("tabular_executed"):
            return "tabular_analyzer"
        return "answer_synthesizer"

    def route_after_reviewer(state: AgentState) -> str:
        if not state.get("docs_executed"):
            return "doc_retriever"
        if not state.get("tabular_executed"):
            return "tabular_analyzer"
        return "answer_synthesizer"

    graph = StateGraph(AgentState)
    graph.add_node("intent_planner", intent_planner)
    graph.add_node("doc_retriever", doc_retriever)
    graph.add_node("tabular_analyzer", tabular_analyzer)
    graph.add_node("analytics_sql_agent", analytics_sql_agent)
    graph.add_node("evidence_reviewer", evidence_reviewer)
    graph.add_node("answer_synthesizer", answer_synthesizer)
    graph.add_node("citation_validator", citation_validator)
    graph.add_node("refused_end", refused_end)

    graph.set_entry_point("intent_planner")
    graph.add_conditional_edges(
        "intent_planner",
        route_after_planner,
        {
            "refused_end": "refused_end",
            "doc_retriever": "doc_retriever",
            "analytics_sql_agent": "analytics_sql_agent",
        },
    )
    graph.add_conditional_edges(
        "doc_retriever",
        route_after_docs,
        {
            "tabular_analyzer": "tabular_analyzer",
            "analytics_sql_agent": "analytics_sql_agent",
            "answer_synthesizer": "answer_synthesizer",
        },
    )
    graph.add_conditional_edges(
        "tabular_analyzer",
        route_after_tabular,
        {
            "analytics_sql_agent": "analytics_sql_agent",
            "answer_synthesizer": "answer_synthesizer",
        },
    )
    graph.add_conditional_edges(
        "analytics_sql_agent",
        route_after_sql,
        {
            "refused_end": "refused_end",
            "evidence_reviewer": "evidence_reviewer",
            "tabular_analyzer": "tabular_analyzer",
            "answer_synthesizer": "answer_synthesizer",
        },
    )
    graph.add_conditional_edges(
        "evidence_reviewer",
        route_after_reviewer,
        {
            "doc_retriever": "doc_retriever",
            "tabular_analyzer": "tabular_analyzer",
            "answer_synthesizer": "answer_synthesizer",
        },
    )
    graph.add_edge("answer_synthesizer", "citation_validator")
    graph.add_edge("citation_validator", END)
    graph.add_edge("refused_end", END)

    compiled = graph.compile()
    initial_state: AgentState = {
        "question": question,
        "requested_mode": requested_mode,
        "top_k": top_k,
        "document_ids": document_ids,
        "trace": [],
    }
    return compiled.invoke(initial_state)  # type: ignore[return-value]
