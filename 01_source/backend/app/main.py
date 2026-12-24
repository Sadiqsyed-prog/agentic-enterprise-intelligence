"""FastAPI application entrypoint for the Agentic Enterprise Intelligence System."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.admin.router import router as admin_router
from app.agents.router import router as chat_router
from app.analytics.router import router as analytics_router
from app.api.health import router as health_router
from app.auth.router import router as auth_router
from app.core.config import get_settings
from app.core.logging_utils import configure_logging
from app.db.seed import run_startup_bootstrap
from app.evaluation.router import router as evaluation_router
from app.ingestion.router import router as documents_router
from app.reports.router import router as reports_router


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    """Initialize logging, DB tables, and optional synthetic demo fixtures on startup."""
    configure_logging()
    run_startup_bootstrap()
    yield


def create_app() -> FastAPI:
    """Construct and configure the FastAPI application."""
    settings = get_settings()
    app = FastAPI(
        title=settings.app_name,
        version="0.1.0",
        description=(
            "Enterprise Hybrid RAG, Safe NL-to-SQL Analytics, and LangGraph Orchestration Platform "
            "(Aditya College of Engineering, CSE Batch CS20)"
        ),
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type"],
    )

    prefix = settings.api_v1_prefix
    app.include_router(health_router, prefix=prefix)
    app.include_router(auth_router, prefix=prefix)
    app.include_router(documents_router, prefix=prefix)
    app.include_router(analytics_router, prefix=prefix)
    app.include_router(chat_router, prefix=prefix)
    app.include_router(reports_router, prefix=prefix)
    app.include_router(evaluation_router, prefix=prefix)
    app.include_router(admin_router, prefix=prefix)
    return app


app = create_app()
