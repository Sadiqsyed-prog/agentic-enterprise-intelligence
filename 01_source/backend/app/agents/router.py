"""Chat orchestration and conversation history routes (/api/v1/chat/*)."""

import time

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.agents.graph import run_enterprise_agent_graph
from app.agents.schemas import (
    ChatMessageOut,
    ChatQueryRequest,
    ChatQueryResponse,
    ChatSessionDetailOut,
    ChatSessionOut,
    CitationOut,
    TokenUsageOut,
    TraceStepOut,
)
from app.auth.dependencies import get_current_user
from app.core.config import get_settings
from app.core.rate_limit import client_rate_key, rate_limiter
from app.db.base import utc_now
from app.db.models import ChatMessage, ChatSession, User
from app.db.session import get_db

router = APIRouter(prefix="/chat", tags=["chat"])


@router.post("/query", response_model=ChatQueryResponse)
def query_intelligence(
    payload: ChatQueryRequest,
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ChatQueryResponse:
    """Execute the LangGraph multi-step query pipeline and persist session history."""
    settings = get_settings()
    rate_limiter.check(
        client_rate_key(request, f"chat_query:{user.id}"),
        settings.query_rate_limit_per_minute,
    )

    t0 = time.perf_counter()

    if payload.session_id:
        session = db.get(ChatSession, payload.session_id)
        if not session or session.user_id != user.id:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Chat session not found.",
            )
    else:
        title = payload.question.strip()[:80]
        session = ChatSession(user_id=user.id, title=title)
        db.add(session)
        db.flush()

    user_msg = ChatMessage(
        session_id=session.id,
        role="user",
        content=payload.question.strip(),
        citations_json=[],
        agent_trace_json=[],
    )
    db.add(user_msg)
    db.flush()

    final_state = run_enterprise_agent_graph(
        db,
        question=payload.question,
        requested_mode=payload.mode,
        top_k=payload.top_k,
        document_ids=payload.document_ids,
        user=user,
        request=request,
    )
    latency_ms = round((time.perf_counter() - t0) * 1000, 2)

    citations = list(final_state.get("citations") or [])
    trace = list(final_state.get("trace") or [])
    sql_result = final_state.get("sql_result")
    token_usage = final_state.get("token_usage")
    grounding = str(final_state.get("grounding_status") or "insufficient_evidence")
    answer = str(final_state.get("final_answer") or "")
    route_taken = str(final_state.get("route_mode") or payload.mode)
    llm_provider = str(final_state.get("llm_provider") or settings.llm_provider)
    llm_model = str(final_state.get("llm_model") or settings.llm_model)

    assistant_msg = ChatMessage(
        session_id=session.id,
        role="assistant",
        content=answer,
        grounding_status=grounding,
        citations_json=citations,
        agent_trace_json=trace,
        sql_result_json=sql_result,
        token_usage_json=token_usage,
        latency_ms=latency_ms,
    )
    session.updated_at = utc_now()
    db.add(assistant_msg)
    db.commit()
    db.refresh(assistant_msg)

    return ChatQueryResponse(
        session_id=session.id,
        message_id=assistant_msg.id,
        question=payload.question,
        route_taken=route_taken,
        answer=answer,
        grounding_status=grounding,  # type: ignore[arg-type]
        citations=[CitationOut(**c) for c in citations],
        agent_trace=[TraceStepOut(**t) for t in trace],
        sql_result=sql_result,
        token_usage=TokenUsageOut(**token_usage) if token_usage else None,
        llm_provider=llm_provider,
        llm_model=llm_model,
        latency_ms=latency_ms,
    )


@router.get("/sessions", response_model=list[ChatSessionOut])
def list_sessions(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[ChatSession]:
    """List chat sessions belonging to the authenticated user."""
    stmt = (
        select(ChatSession)
        .where(ChatSession.user_id == user.id)
        .order_by(ChatSession.updated_at.desc())
    )
    return list(db.scalars(stmt).all())


@router.get("/sessions/{session_id}", response_model=ChatSessionDetailOut)
def get_session_detail(
    session_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ChatSessionDetailOut:
    """Retrieve a user's chat session with messages, citations, and traces."""
    session = db.get(ChatSession, session_id)
    if not session or (session.user_id != user.id and user.role != "admin"):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Chat session not found.")

    msgs = list(
        db.scalars(
            select(ChatMessage)
            .where(ChatMessage.session_id == session.id)
            .order_by(ChatMessage.created_at.asc())
        ).all()
    )
    return ChatSessionDetailOut(
        id=session.id,
        title=session.title,
        created_at=session.created_at,
        updated_at=session.updated_at,
        messages=[ChatMessageOut.model_validate(m) for m in msgs],
    )


@router.delete("/sessions/{session_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_session(
    session_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    """Delete a user's chat session."""
    session = db.get(ChatSession, session_id)
    if not session or (session.user_id != user.id and user.role != "admin"):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Chat session not found.")
    db.delete(session)
    db.commit()
