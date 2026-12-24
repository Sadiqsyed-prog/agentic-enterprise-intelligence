"""Hybrid retrieval engine combining vector cosine similarity, BM25, RRF, and reranking."""

import re
from dataclasses import dataclass
from typing import Any

import numpy as np
from rank_bm25 import BM25Okapi
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.models import Document, DocumentChunk
from app.ingestion.embeddings import get_embedding_provider
from app.retrieval.reranker import content_terms, get_reranker

_TOKEN_RE = re.compile(r"[a-z0-9_]+")


@dataclass
class RetrievedChunk:
    """Provenance-rich retrieved chunk with component and fused scores."""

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

    def to_dict(self) -> dict[str, Any]:
        return {
            "chunk_id": self.chunk_id,
            "document_id": self.document_id,
            "document_name": self.document_name,
            "file_ext": self.file_ext,
            "chunk_index": self.chunk_index,
            "content": self.content,
            "page_number": self.page_number,
            "section_heading": self.section_heading,
            "sheet_name": self.sheet_name,
            "row_range": self.row_range,
            "vector_score": self.vector_score,
            "bm25_score": self.bm25_score,
            "rrf_score": self.rrf_score,
            "rerank_score": self.rerank_score,
            "final_score": self.final_score,
        }


def tokenize_bm25(text: str) -> list[str]:
    """Tokenize enterprise text preserving SKUs, codes, and section headings."""
    return _TOKEN_RE.findall(text.lower())


def hybrid_search(
    db: Session,
    query: str,
    *,
    top_k: int | None = None,
    document_ids: list[str] | None = None,
) -> list[RetrievedChunk]:
    """Run hybrid vector + BM25 search with Reciprocal Rank Fusion and optional reranker."""
    settings = get_settings()
    limit = top_k or settings.retrieval_top_k
    cleaned_query = query.strip()
    if not cleaned_query:
        return []

    stmt = (
        select(DocumentChunk, Document)
        .join(Document, DocumentChunk.document_id == Document.id)
        .where(Document.status == "ready")
    )
    if document_ids:
        stmt = stmt.where(Document.id.in_(document_ids))

    rows = list(db.execute(stmt).all())
    if not rows:
        return []

    embedder = get_embedding_provider()
    query_vec = np.asarray(embedder.embed_query(cleaned_query), dtype=np.float32)
    q_norm = float(np.linalg.norm(query_vec))
    if q_norm > 1e-12:
        query_vec = query_vec / q_norm

    chunks: list[DocumentChunk] = [row[0] for row in rows]
    docs: list[Document] = [row[1] for row in rows]
    n_chunks = len(chunks)

    # 1. Dense Vector Similarity Scores
    vector_scores = np.zeros(n_chunks, dtype=np.float32)
    dialect_name = db.bind.dialect.name if db.bind is not None else "sqlite"

    if dialect_name == "postgresql":
        pg_stmt = (
            select(
                DocumentChunk.id,
                (1.0 - DocumentChunk.embedding.cosine_distance(query_vec.tolist())).label("sim"),
            )
            .join(Document, DocumentChunk.document_id == Document.id)
            .where(Document.status == "ready")
            .where(DocumentChunk.embedding.is_not(None))
            .order_by(DocumentChunk.embedding.cosine_distance(query_vec.tolist()))
            .limit(max(limit * 6, 30))
        )
        if document_ids:
            pg_stmt = pg_stmt.where(Document.id.in_(document_ids))
        pg_score_map = {str(row[0]): float(row[1]) for row in db.execute(pg_stmt).all()}
        for idx, chunk in enumerate(chunks):
            vector_scores[idx] = max(0.0, pg_score_map.get(chunk.id, 0.0))
    else:
        for idx, chunk in enumerate(chunks):
            if chunk.embedding:
                vec = np.asarray(chunk.embedding, dtype=np.float32)
                v_norm = float(np.linalg.norm(vec))
                if v_norm > 1e-12:
                    vector_scores[idx] = max(0.0, float(np.dot(vec / v_norm, query_vec)))

    # 2. BM25 Lexical Scores
    corpus_tokens = [
        tokenize_bm25(f"{doc.filename} {chunk.section_heading or ''} {chunk.content}")
        for chunk, doc in zip(chunks, docs, strict=True)
    ]
    query_tokens = tokenize_bm25(cleaned_query)
    bm25_raw = np.zeros(n_chunks, dtype=np.float32)
    if query_tokens and any(corpus_tokens):
        bm25_index = BM25Okapi(corpus_tokens)
        bm25_raw = np.asarray(bm25_index.get_scores(query_tokens), dtype=np.float32)
        bm25_raw = np.maximum(bm25_raw, 0.0)

    max_bm25 = float(np.max(bm25_raw)) if n_chunks > 0 else 0.0
    bm25_norm = bm25_raw / max_bm25 if max_bm25 > 1e-9 else np.zeros(n_chunks, dtype=np.float32)

    # 3. Reciprocal Rank Fusion (RRF)
    vec_order = np.argsort(-vector_scores, kind="mergesort")
    bm25_order = np.argsort(-bm25_raw, kind="mergesort")
    vec_ranks = {int(idx): rank + 1 for rank, idx in enumerate(vec_order)}
    bm25_ranks = {int(idx): rank + 1 for rank, idx in enumerate(bm25_order)}

    rrf_k = settings.hybrid_rrf_k
    w_vec = settings.hybrid_vector_weight
    w_bm25 = settings.hybrid_bm25_weight

    # Guard against background hash-cosine noise on out-of-corpus queries.
    meaningful_q_terms = set(content_terms(cleaned_query))

    candidates: list[RetrievedChunk] = []
    for idx in range(n_chunks):
        v_score = float(vector_scores[idx])
        b_raw = float(bm25_raw[idx])
        b_norm = float(bm25_norm[idx])

        chunk = chunks[idx]
        doc = docs[idx]
        chunk_text = f"{doc.filename} {chunk.section_heading or ''} {chunk.content}"
        chunk_terms = set(content_terms(chunk_text))
        term_overlap = len(meaningful_q_terms & chunk_terms)
        q_count = max(len(meaningful_q_terms), 1)
        overlap_ratio = term_overlap / q_count

        # Guard against incidental single-word noise on multi-term out-of-corpus queries.
        if term_overlap == 0 and v_score < 0.30:
            continue
        if q_count >= 3 and term_overlap == 1 and overlap_ratio < 0.35 and v_score < 0.28:
            continue
        if b_raw <= 0.0 and v_score < 0.25:
            continue

        rrf = 0.0
        if v_score > 0.05:
            rrf += w_vec / (rrf_k + vec_ranks[idx])
        if b_raw > 0.0:
            rrf += w_bm25 / (rrf_k + bm25_ranks[idx])

        if rrf <= 0.0:
            continue

        candidates.append(
            RetrievedChunk(
                chunk_id=chunk.id,
                document_id=doc.id,
                document_name=doc.filename,
                file_ext=doc.file_ext,
                chunk_index=chunk.chunk_index,
                content=chunk.content,
                page_number=chunk.page_number,
                section_heading=chunk.section_heading,
                sheet_name=chunk.sheet_name,
                row_range=chunk.row_range,
                vector_score=round(v_score, 4),
                bm25_score=round(b_norm, 4),
                rrf_score=round(rrf, 6),
                rerank_score=0.0,
                final_score=round(rrf, 6),
            )
        )

    if not candidates:
        return []

    # Sort by RRF descending before optional reranker over top pool
    candidates.sort(key=lambda c: c.rrf_score, reverse=True)
    rerank_pool = candidates[: max(limit * 3, 15)]

    reranker = get_reranker()
    rerank_scores = reranker.score_pairs(
        cleaned_query,
        [f"{c.section_heading or ''} {c.content}" for c in rerank_pool],
    )
    max_rrf = max((c.rrf_score for c in rerank_pool), default=1.0) or 1.0

    for item, r_score in zip(rerank_pool, rerank_scores, strict=True):
        item.rerank_score = round(float(r_score), 4)
        if settings.reranker_provider == "none":
            item.final_score = round(item.rrf_score, 6)
        else:
            norm_rrf = item.rrf_score / max_rrf
            item.final_score = round(0.60 * norm_rrf + 0.40 * max(float(r_score), 0.0), 6)

    rerank_pool.sort(key=lambda c: c.final_score, reverse=True)
    return rerank_pool[:limit]
