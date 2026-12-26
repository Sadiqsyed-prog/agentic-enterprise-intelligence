"""Metadata-aware text chunker preserving page, section, sheet, and row provenance."""

from dataclasses import dataclass, field
from typing import Any

from app.ingestion.parsers import ExtractedSegment
from app.retrieval.tokens import estimate_tokens


@dataclass
class ChunkPayload:
    """Chunk ready for embedding and database persistence."""

    chunk_index: int
    content: str
    page_number: int | None
    section_heading: str | None
    sheet_name: str | None
    row_range: str | None
    char_start: int
    char_end: int
    token_count: int
    metadata: dict[str, Any] = field(default_factory=dict)


def _split_with_overlap(text: str, chunk_size: int, overlap: int) -> list[tuple[int, int, str]]:
    """Split text on whitespace/newline boundaries while tracking character offsets."""
    cleaned = text.strip()
    if not cleaned:
        return []
    if len(cleaned) <= chunk_size:
        return [(0, len(cleaned), cleaned)]

    slices: list[tuple[int, int, str]] = []
    start = 0
    text_len = len(cleaned)

    while start < text_len:
        end = min(start + chunk_size, text_len)
        if end < text_len:
            # Prefer breaking cleanly on paragraph, newline, or space boundary.
            window = cleaned[start:end]
            for sep in ("\n\n", "\n", ". ", " "):
                pos = window.rfind(sep)
                if pos >= int(chunk_size * 0.45):
                    end = start + pos + len(sep)
                    break

        piece = cleaned[start:end].strip()
        if piece:
            slices.append((start, end, piece))

        if end >= text_len:
            break
        next_start = max(end - overlap, start + 1)
        start = next_start

    return slices


def chunk_segments(
    segments: list[ExtractedSegment],
    *,
    chunk_size: int = 750,
    overlap: int = 120,
) -> list[ChunkPayload]:
    """Convert extracted document segments into bounded, provenance-preserving chunks."""
    chunks: list[ChunkPayload] = []
    running_index = 0

    for segment in segments:
        pieces = _split_with_overlap(segment.text, chunk_size=chunk_size, overlap=overlap)
        for char_start, char_end, content in pieces:
            token_count = estimate_tokens(content)
            chunks.append(
                ChunkPayload(
                    chunk_index=running_index,
                    content=content,
                    page_number=segment.page_number,
                    section_heading=segment.section_heading,
                    sheet_name=segment.sheet_name,
                    row_range=segment.row_range,
                    char_start=char_start,
                    char_end=char_end,
                    token_count=token_count,
                    metadata=dict(segment.metadata),
                )
            )
            running_index += 1

    return chunks
