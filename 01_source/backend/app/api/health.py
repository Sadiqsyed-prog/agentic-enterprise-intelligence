"""Health and runtime configuration diagnostic endpoint (zero secrets exposed)."""

from typing import Any

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from app.agents.llm_provider import probe_local_ollama
from app.core.config import get_effective_llm_config, get_settings, is_local_base_url
from app.db.models import Document, DocumentChunk
from app.db.session import get_db, open_readonly_analytics_connection

router = APIRouter(tags=["health"])


class HealthResponse(BaseModel):
    status: str
    app_name: str
    environment: str
    database_dialect: str
    database_connected: bool
    analytics_db_connected: bool
    llm_provider: str
    llm_model: str
    llm_api_key_configured: bool
    embedding_provider: str
    embedding_model: str
    reranker_provider: str
    document_count: int
    chunk_count: int


@router.get("/health", response_model=HealthResponse)
def health_check(db: Session = Depends(get_db)) -> HealthResponse:
    """Report application, database, and provider readiness without exposing secrets."""
    settings = get_settings()
    dialect = db.bind.dialect.name if db.bind is not None else "unknown"
    db_connected = False
    doc_count = 0
    chunk_count = 0

    try:
        db.execute(text("SELECT 1"))
        db_connected = True
        doc_count = int(db.scalar(select(func.count()).select_from(Document)) or 0)
        chunk_count = int(db.scalar(select(func.count()).select_from(DocumentChunk)) or 0)
    except Exception:
        db_connected = False

    analytics_connected = False
    try:
        conn = open_readonly_analytics_connection()
        try:
            if isinstance(conn, Session):
                conn.execute(text("SELECT 1"))
            else:
                conn.execute("SELECT 1")
            analytics_connected = True
        finally:
            conn.close()
    except Exception:
        analytics_connected = False

    active_provider, active_model = get_effective_llm_config()
    key_configured = bool(
        (active_provider == "gemini" and settings.gemini_api_key)
        or (
            active_provider == "openai_compatible"
            and (
                bool(settings.openai_compat_api_key)
                or is_local_base_url(settings.openai_compat_base_url)
            )
        )
        or active_provider in {"deterministic_offline", "local_ollama"}
    )

    return HealthResponse(
        status="ok" if (db_connected and analytics_connected) else "degraded",
        app_name=settings.app_name,
        environment=settings.app_env,
        database_dialect=dialect,
        database_connected=db_connected,
        analytics_db_connected=analytics_connected,
        llm_provider=active_provider,
        llm_model=active_model,
        llm_api_key_configured=key_configured,
        embedding_provider=settings.embedding_provider,
        embedding_model=settings.embedding_model,
        reranker_provider=settings.reranker_provider,
        document_count=doc_count,
        chunk_count=chunk_count,
    )


@router.get("/health/local-llm")
def local_llm_status() -> dict[str, Any]:
    """Probe local Ollama availability and installed models safely without secrets."""
    return probe_local_ollama()
