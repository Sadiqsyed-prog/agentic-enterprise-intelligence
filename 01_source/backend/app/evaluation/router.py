"""Evaluation API routes (/api/v1/evaluation/*)."""

from datetime import datetime
from typing import Any

from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.dependencies import get_current_user, require_roles
from app.db.models import EvaluationRun, User
from app.db.session import get_db
from app.evaluation.harness import run_benchmark_evaluation

router = APIRouter(prefix="/evaluation", tags=["evaluation"])


class EvaluationRunOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    dataset_name: str
    llm_provider: str
    embedding_provider: str
    reranker_provider: str
    metrics_json: dict[str, Any]
    details_json: list[dict[str, Any]]
    created_at: datetime


@router.get("/latest", response_model=EvaluationRunOut | None)
def get_latest_evaluation(
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> EvaluationRun | None:
    """Return the most recent persisted benchmark evaluation scorecard."""
    stmt = select(EvaluationRun).order_by(EvaluationRun.created_at.desc()).limit(1)
    return db.scalar(stmt)


@router.post("/run", response_model=EvaluationRunOut)
def trigger_evaluation_run(
    user: User = Depends(require_roles("analyst", "admin")),
    db: Session = Depends(get_db),
) -> EvaluationRun:
    """Execute the curated RAG + NL-to-SQL benchmark suite and persist metrics."""
    result = run_benchmark_evaluation(db, user=user, persist=True)
    record = db.get(EvaluationRun, result["id"])
    assert record is not None
    return record
