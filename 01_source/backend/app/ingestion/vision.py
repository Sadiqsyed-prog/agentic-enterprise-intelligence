"""Selective ingest-once visual/OCR extraction using the single configured GEMINI_API_KEY.

Uses pure `pypdf.PdfWriter` page slicing (zero PyMuPDF/poppler/Tesseract/PyTorch deps)
to send ONLY flagged scanned, chart, or visual pages as native PDF/image `inlineData`
to Google AI Studio's Gemini REST API when explicitly opted in.
"""

from __future__ import annotations

import base64
import io
import logging
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import httpx
from pypdf import PdfReader, PdfWriter

from app.core.config import get_settings

logger = logging.getLogger(__name__)
_PAGE_MARKER_RE = re.compile(r"^\s*\[PAGE\s+(\d+)\]\s*$", re.IGNORECASE | re.MULTILINE)

_IMAGE_MIME = {
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".webp": "image/webp",
}

_PDF_VISION_PROMPT = (
    "Extract ALL readable text, structured tables (as compact Markdown tables), and concise "
    "chart/diagram takeaways (values, axes, labels, trends) from these document pages. "
    "Prefix each page strictly with `[PAGE N]` using the exact original page numbers listed below. "
    "Never invent values that are not visible. Keep chart summaries under 80 words each."
)

_IMAGE_VISION_PROMPT = (
    "Extract ALL readable text, structured tables (as compact Markdown tables), and a concise "
    "factual description of any charts, diagrams, or visual elements in this image. "
    "Never invent values that are not visible. Keep descriptions concise and grounded."
)


@dataclass
class VisionExtractionResult:
    """Structured result + exact API token usage from selective vision extraction."""

    status: str  # disabled | skipped_no_key | skipped_no_egress | completed | failed
    page_texts: dict[int, str] = field(default_factory=dict)
    pages_processed: int = 0
    model_used: str | None = None
    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0
    error: str | None = None


def is_gemini_vision_enabled() -> tuple[bool, str]:
    """Check explicit privacy gate, provider setting, and single GEMINI_API_KEY availability."""
    settings = get_settings()
    if settings.vision_provider != "gemini":
        return False, "disabled"
    if not settings.allow_external_vision_egress:
        return False, "skipped_no_egress"
    if not settings.gemini_api_key:
        return False, "skipped_no_key"
    return True, "enabled"


def _slice_pdf_pages(file_path: Path, page_numbers: list[int]) -> bytes:
    """Extract only specified 1-indexed pages into a compact in-memory PDF."""
    reader = PdfReader(str(file_path))
    writer = PdfWriter()
    total = len(reader.pages)
    for num in page_numbers:
        if 1 <= num <= total:
            writer.add_page(reader.pages[num - 1])
    buf = io.BytesIO()
    writer.write(buf)
    return buf.getvalue()


def _call_gemini_inline(
    *,
    raw_bytes: bytes,
    mime_type: str,
    prompt_text: str,
    model_name: str,
    api_key: str,
    timeout_s: float,
) -> tuple[str, int, int, int]:
    """Send inline PDF or image bytes to Gemini generateContent using x-goog-api-key."""
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}:generateContent"
    encoded = base64.b64encode(raw_bytes).decode("ascii")
    payload: dict[str, Any] = {
        "contents": [
            {
                "parts": [
                    {"inlineData": {"mimeType": mime_type, "data": encoded}},
                    {"text": prompt_text},
                ]
            }
        ],
        "generationConfig": {"temperature": 0.0, "maxOutputTokens": 2048},
    }
    with httpx.Client(timeout=max(timeout_s, 45.0)) as client:
        resp = client.post(url, headers={"x-goog-api-key": api_key}, json=payload)
        resp.raise_for_status()
        body = resp.json()

    parts = body["candidates"][0]["content"]["parts"]
    text = "".join(p.get("text", "") for p in parts if not p.get("thought")).strip()
    meta = body.get("usageMetadata") or {}
    p_tok = int(meta.get("promptTokenCount") or 0)
    c_tok = int(meta.get("candidatesTokenCount") or 0)
    t_tok = int(meta.get("totalTokenCount") or (p_tok + c_tok))
    return text, p_tok, c_tok, t_tok


def _split_marked_pages(text: str, expected_pages: list[int]) -> dict[int, str]:
    """Parse `[PAGE N]` sections back into original 1-indexed page numbers."""
    matches = list(_PAGE_MARKER_RE.finditer(text))
    if not matches:
        # Single-page request fallback
        if len(expected_pages) == 1 and text.strip():
            return {expected_pages[0]: text.strip()}
        return {expected_pages[0]: text.strip()} if expected_pages and text.strip() else {}

    out: dict[int, str] = {}
    for i, match in enumerate(matches):
        page_num = int(match.group(1))
        start = match.end()
        end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        body = text[start:end].strip()
        if body:
            out[page_num] = body
    return out


def extract_visual_pdf_pages(file_path: Path, page_numbers: list[int]) -> VisionExtractionResult:
    """Selectively transcribe ONLY flagged scanned/visual PDF pages via single-key Gemini."""
    enabled, reason = is_gemini_vision_enabled()
    if not enabled:
        return VisionExtractionResult(status=reason)

    settings = get_settings()
    target_pages = sorted(set(page_numbers))[: settings.vision_max_pages_per_doc]
    if not target_pages:
        return VisionExtractionResult(status="skipped_no_visual_pages")

    model_name = settings.vision_model or settings.llm_model
    try:
        mini_pdf = _slice_pdf_pages(file_path, target_pages)
        prompt = (
            f"{_PDF_VISION_PROMPT}\n\n"
            f"Original page numbers in order of the attached PDF: {target_pages}"
        )
        text, p_tok, c_tok, t_tok = _call_gemini_inline(
            raw_bytes=mini_pdf,
            mime_type="application/pdf",
            prompt_text=prompt,
            model_name=model_name,
            api_key=settings.gemini_api_key or "",
            timeout_s=settings.llm_timeout_seconds,
        )
        page_map = _split_marked_pages(text, target_pages)
        return VisionExtractionResult(
            status="completed" if page_map else "empty_output",
            page_texts=page_map,
            pages_processed=len(target_pages),
            model_used=model_name,
            prompt_tokens=p_tok,
            completion_tokens=c_tok,
            total_tokens=t_tok,
        )
    except Exception as exc:
        logger.warning("Gemini visual PDF extraction failed: %s", exc)
        return VisionExtractionResult(status="failed", model_used=model_name, error=str(exc))


def extract_image_document(file_path: Path, file_ext: str) -> VisionExtractionResult:
    """Transcribe an uploaded standalone image (.png/.jpg/.jpeg/.webp) via single-key Gemini."""
    enabled, reason = is_gemini_vision_enabled()
    if not enabled:
        return VisionExtractionResult(status=reason)

    settings = get_settings()
    model_name = settings.vision_model or settings.llm_model
    mime_type = _IMAGE_MIME.get(file_ext.lower(), "image/png")
    try:
        raw_bytes = file_path.read_bytes()
        text, p_tok, c_tok, t_tok = _call_gemini_inline(
            raw_bytes=raw_bytes,
            mime_type=mime_type,
            prompt_text=_IMAGE_VISION_PROMPT,
            model_name=model_name,
            api_key=settings.gemini_api_key or "",
            timeout_s=settings.llm_timeout_seconds,
        )
        page_map = {1: text} if text else {}
        return VisionExtractionResult(
            status="completed" if page_map else "empty_output",
            page_texts=page_map,
            pages_processed=1,
            model_used=model_name,
            prompt_tokens=p_tok,
            completion_tokens=c_tok,
            total_tokens=t_tok,
        )
    except Exception as exc:
        logger.warning("Gemini image extraction failed: %s", exc)
        return VisionExtractionResult(status="failed", model_used=model_name, error=str(exc))
