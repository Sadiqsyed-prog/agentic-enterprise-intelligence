"""Pydantic schemas for PDF/CSV report exports."""

from typing import Any, Literal

from pydantic import BaseModel, Field


class ReportExportRequest(BaseModel):
    format: Literal["pdf", "csv"] = "pdf"
    title: str = Field(default="Enterprise Intelligence Grounded Report", max_length=200)
    message_id: str | None = None
    question: str | None = None
    answer: str | None = None
    grounding_status: str | None = None
    citations: list[dict[str, Any]] = Field(default_factory=list)
    columns: list[str] = Field(default_factory=list)
    rows: list[dict[str, Any]] = Field(default_factory=list)
    generated_sql: str | None = None
