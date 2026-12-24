"""Pydantic schemas for document management and hybrid search responses."""

from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class DocumentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    filename: str
    content_type: str
    file_ext: str
    file_size_bytes: int
    sha256_hash: str
    status: str
    chunk_count: int
    page_count: int
    is_demo: bool
    uploaded_by: str | None
    metadata_json: dict[str, Any]
    created_at: datetime


class DocumentChunkOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    document_id: str
    chunk_index: int
    content: str
    page_number: int | None
    section_heading: str | None
    sheet_name: str | None
    row_range: str | None
    token_count: int


class DocumentSearchRequest(BaseModel):
    query: str = Field(min_length=2, max_length=1000)
    top_k: int = Field(default=6, ge=1, le=20)
    document_ids: list[str] | None = None


class RetrievedChunkOut(BaseModel):
    chunk_id: str
    document_id: str
    document_name: str
    file_ext: str
    chunk_index: int
    content: str
    page_number: int | None
    section_heading: str | None
    sheet_name: str | None
    row_range: str | None
    vector_score: float
    bm25_score: float
    rrf_score: float
    rerank_score: float
    final_score: float
