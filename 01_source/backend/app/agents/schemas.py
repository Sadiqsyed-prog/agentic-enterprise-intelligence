"""Pydantic schemas for LangGraph orchestration, chat history, citations, and traces."""

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class CitationOut(BaseModel):
    citation_id: str
    source_type: Literal["document", "sql_analytics"]
    document_id: str | None = None
    document_name: str | None = None
    page_number: int | None = None
    section_heading: str | None = None
    sheet_name: str | None = None
    row_range: str | None = None
    chunk_id: str | None = None
    table_names: list[str] = Field(default_factory=list)
    executed_sql: str | None = None
    row_count: int | None = None
    score: float | None = None
    excerpt: str


class TraceStepOut(BaseModel):
    node: str
    status: str
    duration_ms: float
    summary: str


class TokenUsageOut(BaseModel):
    prompt_tokens: int
    system_query_tokens: int = 0
    context_tokens_raw: int
    context_tokens_sent: int
    completion_tokens: int
    total_tokens: int
    tokens_saved: int = 0
    savings_pct: float = 0.0
    budget_limit: int = 1800
    chunks_raw: int = 0
    chunks_kept: int = 0
    source: str
    tokenizer: str


class ChatQueryRequest(BaseModel):
    question: str = Field(min_length=2, max_length=3000)
    session_id: str | None = None
    mode: Literal["auto", "doc_qa", "analytics_sql", "hybrid"] = "auto"
    top_k: int = Field(default=6, ge=1, le=15)
    document_ids: list[str] | None = None


class ChatQueryResponse(BaseModel):
    session_id: str
    message_id: str
    question: str
    route_taken: str
    answer: str
    grounding_status: Literal[
        "grounded", "partially_grounded", "insufficient_evidence", "refused"
    ]
    citations: list[CitationOut]
    agent_trace: list[TraceStepOut]
    sql_result: dict[str, Any] | None = None
    token_usage: TokenUsageOut | None = None
    llm_provider: str
    llm_model: str
    latency_ms: float


class ChatMessageOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    session_id: str
    role: str
    content: str
    grounding_status: str | None
    citations_json: list[dict[str, Any]]
    agent_trace_json: list[dict[str, Any]]
    sql_result_json: dict[str, Any] | None
    token_usage_json: dict[str, Any] | None = None
    latency_ms: float | None
    created_at: datetime


class ChatSessionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    title: str
    created_at: datetime
    updated_at: datetime


class ChatSessionDetailOut(ChatSessionOut):
    messages: list[ChatMessageOut]
