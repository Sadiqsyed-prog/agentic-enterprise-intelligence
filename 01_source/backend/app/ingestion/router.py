"""Document management and hybrid search API routes (/api/v1/documents/*)."""

from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.dependencies import get_current_user, require_roles
from app.db.models import Document, DocumentChunk, User
from app.db.session import get_db
from app.ingestion.schemas import (
    DocumentChunkOut,
    DocumentOut,
    DocumentSearchRequest,
    RetrievedChunkOut,
)
from app.ingestion.service import delete_document_record, ingest_document_bytes
from app.retrieval.hybrid import hybrid_search

router = APIRouter(prefix="/documents", tags=["documents"])


@router.get("", response_model=list[DocumentOut])
def list_documents(
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[Document]:
    """List ingested documents ordered newest first."""
    return list(db.scalars(select(Document).order_by(Document.created_at.desc())).all())


@router.post("/upload", response_model=DocumentOut, status_code=status.HTTP_201_CREATED)
async def upload_document(
    request: Request,
    file: UploadFile = File(...),
    user: User = Depends(require_roles("analyst", "admin")),
    db: Session = Depends(get_db),
) -> Document:
    """Validate, parse, chunk, embed, and store an enterprise document."""
    raw_bytes = await file.read()
    filename = file.filename or "upload.txt"
    return ingest_document_bytes(
        db,
        filename=filename,
        raw_bytes=raw_bytes,
        content_type=file.content_type,
        uploaded_by=user,
        is_demo=False,
        request=request,
    )


@router.get("/{document_id}/chunks", response_model=list[DocumentChunkOut])
def list_document_chunks(
    document_id: str,
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[DocumentChunk]:
    """Inspect extracted chunks and provenance for a document."""
    doc = db.get(Document, document_id)
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found.")
    stmt = (
        select(DocumentChunk)
        .where(DocumentChunk.document_id == document_id)
        .order_by(DocumentChunk.chunk_index.asc())
    )
    return list(db.scalars(stmt).all())


@router.delete("/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_document(
    document_id: str,
    request: Request,
    user: User = Depends(require_roles("analyst", "admin")),
    db: Session = Depends(get_db),
) -> None:
    """Delete a document and its indexed chunks."""
    doc = db.get(Document, document_id)
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found.")
    delete_document_record(db, document=doc, current_user=user, request=request)


@router.post("/search", response_model=list[RetrievedChunkOut])
def search_documents(
    payload: DocumentSearchRequest,
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[RetrievedChunkOut]:
    """Execute hybrid dense + BM25 + RRF + reranked retrieval across indexed chunks."""
    results = hybrid_search(
        db,
        payload.query,
        top_k=payload.top_k,
        document_ids=payload.document_ids,
    )
    return [RetrievedChunkOut(**r.to_dict()) for r in results]
