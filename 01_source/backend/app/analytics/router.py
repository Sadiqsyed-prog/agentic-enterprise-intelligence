"""Enterprise analytics and safe NL-to-SQL API routes (/api/v1/analytics/*)."""

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.analytics.schemas import (
    AnalyticsOverviewResponse,
    AnalyticsQueryRequest,
    AnalyticsQueryResponse,
    AnalyticsSchemaResponse,
)
from app.analytics.service import (
    execute_analytics_question,
    get_analytics_overview,
    get_schema_metadata,
)
from app.auth.dependencies import get_current_user
from app.core.config import get_settings
from app.core.rate_limit import client_rate_key, rate_limiter
from app.db.models import User
from app.db.session import get_db

router = APIRouter(prefix="/analytics", tags=["analytics"])


@router.get("/overview", response_model=AnalyticsOverviewResponse)
def analytics_overview(
    _user: User = Depends(get_current_user),
) -> AnalyticsOverviewResponse:
    """Return read-only executive KPIs and chart series over synthetic enterprise tables."""
    return get_analytics_overview()


@router.get("/schema", response_model=AnalyticsSchemaResponse)
def analytics_schema(
    _user: User = Depends(get_current_user),
) -> AnalyticsSchemaResponse:
    """Return allowlisted tables, columns, forbidden tables, and sample NL questions."""
    return get_schema_metadata()


@router.post("/query", response_model=AnalyticsQueryResponse)
def analytics_query(
    payload: AnalyticsQueryRequest,
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> AnalyticsQueryResponse:
    """Translate natural language (or direct SELECT) into AST-validated read-only SQL."""
    settings = get_settings()
    rate_limiter.check(
        client_rate_key(request, "analytics_query"), settings.query_rate_limit_per_minute
    )
    return execute_analytics_question(db, question=payload.question, user=user, request=request)
