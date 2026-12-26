"""Validated document upload, parsing, chunking, embedding, and lifecycle service."""

import hashlib
import logging
import mimetypes
import re
import uuid
from pathlib import Path

from fastapi import HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.admin.audit import record_audit_event
from app.core.config import SAMPLE_DATA_DIR, get_settings
from app.db.models import Document, DocumentChunk, User
from app.ingestion.chunker import chunk_segments
from app.ingestion.embeddings import get_embedding_provider
from app.ingestion.parsers import ExtractedSegment, parse_document_file, validate_magic_bytes
from app.ingestion.vision import extract_image_document, extract_visual_pdf_pages
from app.retrieval.tokens import tokenizer_mode

logger = logging.getLogger(__name__)
_SAFE_NAME_RE = re.compile(r"[^A-Za-z0-9._-]+")


def sanitize_filename(raw_name: str) -> str:
    """Strip directory components and unsafe characters from an uploaded filename."""
    base = Path(raw_name).name.strip()
    cleaned = _SAFE_NAME_RE.sub("_", base).strip("._")
    if not cleaned:
        return f"document_{uuid.uuid4().hex[:8]}"
    return cleaned[:200]


def ingest_document_bytes(
    db: Session,
    *,
    filename: str,
    raw_bytes: bytes,
    content_type: str | None,
    uploaded_by: User | None,
    is_demo: bool = False,
    request: Request | None = None,
) -> Document:
    """Validate, persist, parse, chunk, and embed an uploaded enterprise document."""
    settings = get_settings()
    safe_name = sanitize_filename(filename)
    file_ext = Path(safe_name).suffix.lower()

    if file_ext not in settings.allowed_extensions_set:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                f"Unsupported file extension '{file_ext}'. "
                f"Allowed: {', '.join(sorted(settings.allowed_extensions_set))}"
            ),
        )
    if not raw_bytes:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file is empty.",
        )
    if len(raw_bytes) > settings.max_upload_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            detail=f"File exceeds maximum allowed size of {settings.max_upload_size_mb} MB.",
        )

    try:
        validate_magic_bytes(raw_bytes, file_ext)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc

    doc_id = str(uuid.uuid4())
    sha256_hash = hashlib.sha256(raw_bytes).hexdigest()

    # Prevent duplicate uploads from consuming persistent volume storage (non-demo uploads)
    if not is_demo:
        existing_dup = db.scalar(
            select(Document).where(Document.sha256_hash == sha256_hash, Document.is_demo.is_(False))
        )
        if existing_dup is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=(
                    f"Duplicate file already indexed as '{existing_dup.filename}' "
                    f"(id={existing_dup.id}). Delete it first or upload a newer version."
                ),
            )

    storage_dir = settings.resolved_upload_dir
    target_path = (storage_dir / f"{doc_id}{file_ext}").resolve()
    if storage_dir not in target_path.parents:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid storage path.")

    target_path.write_bytes(raw_bytes)

    vision_status = "not_needed"
    vision_model_used: str | None = None
    vision_pages_processed = 0
    ingest_tokens_in = 0
    ingest_tokens_out = 0
    ingest_tokens_total = 0
    scanned_pages: list[int] = []
    visual_pages: list[int] = []
    first_meta: dict[str, object] = {}

    try:
        segments, page_count = parse_document_file(target_path, file_ext)
        if segments:
            first_meta = dict(segments[0].metadata or {})
            scanned_pages = [int(p) for p in (first_meta.get("scanned_pages_detected") or [])]
            visual_pages = [int(p) for p in (first_meta.get("visual_pages_detected") or [])]

        # Drop metadata-only sentinel segments before chunking
        text_segments = [
            s for s in segments if not s.metadata.get("metadata_only") and s.text.strip()
        ]

        # Optional selective ingest-once Gemini Vision (strictly gated by egress consent)
        if file_ext in {".png", ".jpg", ".jpeg", ".webp"}:
            vis = extract_image_document(target_path, file_ext)
            vision_status = vis.status
            vision_model_used = vis.model_used
            vision_pages_processed = vis.pages_processed
            ingest_tokens_in = vis.prompt_tokens
            ingest_tokens_out = vis.completion_tokens
            ingest_tokens_total = vis.total_tokens
            if vis.page_texts.get(1):
                text_segments.append(
                    ExtractedSegment(
                        text=vis.page_texts[1],
                        page_number=1,
                        section_heading=f"Visual Extraction ({file_ext.lstrip('.').upper()})",
                        metadata={"source_type": "image", "source_modality": "visual_summary"},
                    )
                )
        elif file_ext == ".pdf" and (scanned_pages or visual_pages):
            target_visual = sorted(set(scanned_pages + visual_pages))
            vis = extract_visual_pdf_pages(target_path, target_visual)
            vision_status = vis.status
            vision_model_used = vis.model_used
            vision_pages_processed = vis.pages_processed
            ingest_tokens_in = vis.prompt_tokens
            ingest_tokens_out = vis.completion_tokens
            ingest_tokens_total = vis.total_tokens
            for p_num, p_text in sorted(vis.page_texts.items()):
                text_segments.append(
                    ExtractedSegment(
                        text=p_text,
                        page_number=p_num,
                        section_heading=f"Visual / OCR Extraction (Page {p_num})",
                        metadata={"source_type": "pdf", "source_modality": "visual_summary"},
                    )
                )

        if (
            vision_status == "completed"
            and uploaded_by is not None
            and not is_demo
        ):
            record_audit_event(
                db,
                action="document.vision_extract",
                resource_type="document",
                resource_id=doc_id,
                status="success",
                user=uploaded_by,
                details={
                    "filename": safe_name,
                    "provider": settings.vision_provider,
                    "model": vision_model_used,
                    "pages_processed": vision_pages_processed,
                    "total_tokens": ingest_tokens_total,
                },
                request=request,
            )

        chunks = chunk_segments(
            text_segments,
            chunk_size=settings.chunk_size_chars,
            overlap=settings.chunk_overlap_chars,
        )
        if not chunks:
            if scanned_pages or visual_pages or file_ext in {".png", ".jpg", ".jpeg", ".webp"}:
                pages_str = ", ".join(str(p) for p in (scanned_pages or visual_pages or [1]))
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                    detail={
                        "message": (
                            f"No selectable text found. Visual/scanned page(s) detected: "
                            f"[{pages_str}]. Vision extraction status='{vision_status}'. "
                            "Enable VISION_PROVIDER=gemini and ALLOW_EXTERNAL_VISION_EGRESS=true "
                            "with your GEMINI_API_KEY to transcribe scanned/visual documents."
                        ),
                        "scanned_pages_detected": scanned_pages,
                        "visual_pages_detected": visual_pages,
                        "vision_status": vision_status,
                    },
                )
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="Document contained no extractable text content.",
            )

        embedder = get_embedding_provider()
        vectors = embedder.embed_texts([c.content for c in chunks])
    except HTTPException:
        target_path.unlink(missing_ok=True)
        raise
    except Exception as exc:
        target_path.unlink(missing_ok=True)
        logger.exception("Document ingestion failed for %s", safe_name)
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=f"Failed to parse or index document: {exc}",
        ) from exc

    detected_mime = content_type or mimetypes.guess_type(safe_name)[0] or "application/octet-stream"
    chunk_tokens_total = sum(c.token_count for c in chunks)
    doc_meta: dict[str, object] = {
        "embedding_provider": settings.embedding_provider,
        "embedding_dimension": settings.embedding_dimension,
        "synthetic_demo": is_demo,
        "tokenizer": tokenizer_mode(),
        "chunk_tokens_total": chunk_tokens_total,
        "vision_provider": settings.vision_provider,
        "vision_status": vision_status,
        "vision_model": vision_model_used,
        "vision_pages_processed": vision_pages_processed,
        "ingest_tokens_in": ingest_tokens_in,
        "ingest_tokens_out": ingest_tokens_out,
        "ingest_tokens_total": ingest_tokens_total,
    }
    if file_ext == ".pdf" and first_meta:
        if first_meta.get("parser_engine"):
            doc_meta["pdf_parser_engine"] = first_meta["parser_engine"]
        if first_meta.get("boilerplate_lines_removed"):
            doc_meta["boilerplate_lines_removed"] = first_meta["boilerplate_lines_removed"]
    if scanned_pages:
        doc_meta["scanned_pages_detected"] = scanned_pages
    if visual_pages:
        doc_meta["visual_pages_detected"] = visual_pages
    doc = Document(
        id=doc_id,
        filename=safe_name,
        storage_path=str(target_path),
        content_type=detected_mime[:120],
        file_ext=file_ext,
        file_size_bytes=len(raw_bytes),
        sha256_hash=sha256_hash,
        status="ready",
        chunk_count=len(chunks),
        page_count=page_count,
        is_demo=is_demo,
        uploaded_by=uploaded_by.id if uploaded_by else None,
        metadata_json=doc_meta,
    )
    db.add(doc)
    db.flush()

    for chunk, vec in zip(chunks, vectors, strict=True):
        db.add(
            DocumentChunk(
                document_id=doc.id,
                chunk_index=chunk.chunk_index,
                content=chunk.content,
                page_number=chunk.page_number,
                section_heading=chunk.section_heading,
                sheet_name=chunk.sheet_name,
                row_range=chunk.row_range,
                char_start=chunk.char_start,
                char_end=chunk.char_end,
                token_count=chunk.token_count,
                embedding=vec,
                metadata_json=chunk.metadata,
            )
        )

    db.commit()
    db.refresh(doc)

    if uploaded_by is not None and not is_demo:
        record_audit_event(
            db,
            action="document.upload",
            resource_type="document",
            resource_id=doc.id,
            status="success",
            user=uploaded_by,
            details={
                "filename": doc.filename,
                "file_ext": doc.file_ext,
                "chunk_count": doc.chunk_count,
                "size_bytes": doc.file_size_bytes,
            },
            request=request,
        )
    return doc


def seed_demo_documents(db: Session, uploader: User | None) -> int:
    """Ingest synthetic enterprise sample documents idempotently when SEED_DEMO_DATA=true."""
    settings = get_settings()
    if not settings.seed_demo_data:
        return 0

    existing_demo_names = set(
        db.scalars(select(Document.filename).where(Document.is_demo.is_(True))).all()
    )
    candidate_paths: list[Path] = []
    docs_dir = SAMPLE_DATA_DIR / "documents"
    if docs_dir.exists():
        candidate_paths.extend(sorted(docs_dir.iterdir()))
    xlsx_summary = SAMPLE_DATA_DIR / "datasets" / "enterprise_summary.xlsx"
    if xlsx_summary.exists():
        candidate_paths.append(xlsx_summary)

    ingested = 0
    for path in candidate_paths:
        if not path.is_file():
            continue
        if path.suffix.lower() not in settings.allowed_extensions_set:
            continue
        safe_name = sanitize_filename(path.name)
        if safe_name in existing_demo_names:
            continue
        raw = path.read_bytes()
        ingest_document_bytes(
            db,
            filename=path.name,
            raw_bytes=raw,
            content_type=mimetypes.guess_type(path.name)[0],
            uploaded_by=uploader,
            is_demo=True,
        )
        ingested += 1
    return ingested


def delete_document_record(
    db: Session,
    *,
    document: Document,
    current_user: User,
    request: Request | None = None,
) -> None:
    """Enforce ownership/admin RBAC and remove document, chunks, and stored file."""
    if current_user.role != "admin" and not (
        current_user.role == "analyst" and document.uploaded_by == current_user.id
    ):
        record_audit_event(
            db,
            action="document.delete_denied",
            resource_type="document",
            resource_id=document.id,
            status="denied",
            user=current_user,
            details={"filename": document.filename},
            request=request,
        )
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only administrators or the uploading analyst may delete this document.",
        )

    settings = get_settings()
    storage_root = settings.resolved_upload_dir
    stored_file = Path(document.storage_path).resolve()
    if storage_root in stored_file.parents:
        stored_file.unlink(missing_ok=True)

    doc_id = document.id
    doc_name = document.filename
    db.delete(document)
    db.commit()

    record_audit_event(
        db,
        action="document.delete",
        resource_type="document",
        resource_id=doc_id,
        status="success",
        user=current_user,
        details={"filename": doc_name},
        request=request,
    )
