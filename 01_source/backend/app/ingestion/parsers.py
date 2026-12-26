"""Metadata-aware parsers for PDF, DOCX, TXT, Markdown, CSV, and XLSX documents."""

import csv
import email
import io
import logging
import re
from dataclasses import dataclass, field
from email import policy as email_policy
from pathlib import Path
from typing import Any

from docx import Document as DocxDocument
from docx.oxml.table import CT_Tbl
from docx.oxml.text.paragraph import CT_P
from docx.table import Table as DocxTable
from docx.text.paragraph import Paragraph as DocxParagraph
from openpyxl import load_workbook
from PIL import Image as PilImage
from pypdf import PdfReader

from app.core.config import get_settings

logger = logging.getLogger(__name__)
_IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".webp"}
_HTML_TAG_RE = re.compile(r"<[^>]+>")


@dataclass
class ExtractedSegment:
    """Normalized text segment carrying source location provenance."""

    text: str
    page_number: int | None = None
    section_heading: str | None = None
    sheet_name: str | None = None
    row_range: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)


def validate_magic_bytes(raw_bytes: bytes, file_ext: str) -> None:
    """Validate basic file header / encoding integrity before parsing."""
    if not raw_bytes:
        raise ValueError("Uploaded file is empty.")

    ext = file_ext.lower()
    if ext == ".pdf":
        if not raw_bytes.lstrip().startswith(b"%PDF"):
            raise ValueError("File extension is .pdf but PDF header (%PDF) is missing.")
    elif ext in {".docx", ".xlsx"}:
        if not raw_bytes.startswith(b"PK\x03\x04"):
            raise ValueError(f"File extension is {ext} but ZIP/Office signature is invalid.")
    elif ext in {".txt", ".md", ".csv", ".eml"}:
        if b"\x00" in raw_bytes[:4096]:
            raise ValueError(f"Binary null bytes detected in text file {ext}.")
        try:
            raw_bytes.decode("utf-8")
        except UnicodeDecodeError:
            try:
                raw_bytes.decode("cp1252")
            except UnicodeDecodeError as exc:
                raise ValueError(f"Unable to decode {ext} file as UTF-8 or Windows-1252.") from exc
    elif ext in _IMAGE_EXTS:
        # Reject mismatched magic bytes & decompression bombs cleanly
        settings = get_settings()
        PilImage.MAX_IMAGE_PIXELS = settings.max_image_pixels
        try:
            with PilImage.open(io.BytesIO(raw_bytes)) as img:
                fmt = (img.format or "").upper()
                allowed = {
                    ".png": {"PNG"},
                    ".jpg": {"JPEG"},
                    ".jpeg": {"JPEG"},
                    ".webp": {"WEBP"},
                }
                if fmt not in allowed.get(ext, set()):
                    raise ValueError(f"Image header format '{fmt}' does not match {ext}.")
                w, h = img.size
                if w * h > settings.max_image_pixels:
                    raise ValueError("Image pixel dimensions exceed safe processing limit.")
        except PilImage.DecompressionBombError as exc:
            raise ValueError("Image exceeds safe decompression pixel limit.") from exc
        except ValueError:
            raise
        except Exception as exc:
            raise ValueError(f"Invalid or corrupted image file for {ext}.") from exc


def _decode_text(file_path: Path) -> str:
    raw = file_path.read_bytes()
    try:
        return raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        return raw.decode("cp1252", errors="replace")


_PAGE_NUM_RE = re.compile(r"^\s*(?:page\s*)?\d+\s*(?:of\s*\d+)?\s*$", re.IGNORECASE)
_SOFT_HYPHEN_RE = re.compile(r"(\w)-\s*\n\s*(\w)")


def _clean_pdf_page_text(raw: str) -> str:
    """Repair soft line-wrap hyphens and collapse noisy vertical spacing."""
    text = raw.replace("\r\n", "\n").replace("\r", "\n").replace("\u00ad", "")
    text = _SOFT_HYPHEN_RE.sub(r"\1\2", text)
    lines = [re.sub(r"[ \t]{2,}", " ", ln).strip() for ln in text.splitlines()]
    # Drop isolated page counter lines like "Page 2 of 10" or "2"
    cleaned = [ln for ln in lines if ln and not _PAGE_NUM_RE.match(ln)]
    return "\n".join(cleaned).strip()


def _strip_repeated_headers_footers(pages_text: list[str]) -> tuple[list[str], int]:
    """Strip exact lines repeated on >=60% of pages (headers/footers) for >=3-page PDFs."""
    if len(pages_text) < 3:
        return pages_text, 0
    threshold = max(2, int(len(pages_text) * 0.6))
    line_page_counts: dict[str, int] = {}
    for page in pages_text:
        for unique_ln in {ln.strip() for ln in page.splitlines() if ln.strip()}:
            if 4 <= len(unique_ln) <= 140:
                line_page_counts[unique_ln] = line_page_counts.get(unique_ln, 0) + 1
    repeated = {ln for ln, count in line_page_counts.items() if count >= threshold}
    if not repeated:
        return pages_text, 0

    stripped_pages: list[str] = []
    removed_count = 0
    for page in pages_text:
        kept: list[str] = []
        for ln in page.splitlines():
            if ln.strip() in repeated:
                removed_count += 1
            else:
                kept.append(ln)
        stripped_pages.append("\n".join(kept).strip())
    return stripped_pages, removed_count


def _try_parse_pdf_pymupdf(file_path: Path) -> tuple[list[ExtractedSegment], int] | None:
    """Use optional PyMuPDF / pymupdf4llm when installed for layout- and table-aware Markdown."""
    import importlib.util

    if importlib.util.find_spec("pymupdf4llm") is not None:
        try:
            import pymupdf4llm

            page_chunks = pymupdf4llm.to_markdown(str(file_path), page_chunks=True)
            segments: list[ExtractedSegment] = []
            for idx, entry in enumerate(page_chunks, start=1):
                md_text = _clean_pdf_page_text(str(entry.get("text") or ""))
                if not md_text:
                    continue
                first_line = md_text.splitlines()[0].lstrip("#").strip()
                segments.append(
                    ExtractedSegment(
                        text=md_text,
                        page_number=int(entry.get("metadata", {}).get("page", idx)),
                        section_heading=first_line[:120] if first_line else None,
                        metadata={"source_type": "pdf", "parser_engine": "pymupdf4llm_markdown"},
                    )
                )
            return segments, max(len(page_chunks), 1)
        except Exception as exc:
            logger.debug("pymupdf4llm parse failed; falling back: %s", exc)

    if importlib.util.find_spec("fitz") is not None:
        try:
            import fitz

            doc = fitz.open(str(file_path))
            raw_pages: list[str] = []
            scanned_pages: list[int] = []
            try:
                for page_idx, page in enumerate(doc, start=1):
                    txt = _clean_pdf_page_text(page.get_text("text", sort=True) or "")
                    if not txt and page.get_images():
                        scanned_pages.append(page_idx)
                    raw_pages.append(txt)
                page_count = len(doc)
            finally:
                doc.close()

            cleaned_pages, removed_lines = _strip_repeated_headers_footers(raw_pages)
            segments = []
            for page_idx, text in enumerate(cleaned_pages, start=1):
                if not text:
                    continue
                lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
                heading = lines[0][:120] if lines and len(lines[0]) <= 120 else None
                segments.append(
                    ExtractedSegment(
                        text=text,
                        page_number=page_idx,
                        section_heading=heading,
                        metadata={
                            "source_type": "pdf",
                            "parser_engine": "pymupdf_layout",
                            "boilerplate_lines_removed": removed_lines,
                            "scanned_pages_detected": scanned_pages,
                        },
                    )
                )
            return segments, max(page_count, 1)
        except Exception as exc:
            logger.debug("PyMuPDF layout parse failed; falling back to pypdf: %s", exc)
    return None


def _count_non_tiny_images(page: Any, *, min_dim: int = 80) -> int:
    """Count meaningful embedded images on a pypdf page (ignoring tiny logos/icons)."""
    try:
        imgs = getattr(page, "images", None) or []
        if not imgs:
            return 0
        count = 0
        for img_obj in imgs:
            try:
                pil_img = getattr(img_obj, "image", None)
                if pil_img is not None:
                    w, h = pil_img.size
                    if w < min_dim and h < min_dim:
                        continue
            except Exception as exc:
                logger.debug("Skipping image size probe: %s", exc)
            count += 1
        return count
    except Exception as exc:
        logger.debug("PDF image inspection failed: %s", exc)
        return 0


def parse_pdf(file_path: Path) -> tuple[list[ExtractedSegment], int]:
    """Extract PDF text per page with boilerplate dedup plus scanned & visual page flags."""
    enhanced = _try_parse_pdf_pymupdf(file_path)
    if enhanced is not None:
        return enhanced

    reader = PdfReader(str(file_path))
    page_count = len(reader.pages)
    raw_pages: list[str] = []
    scanned_pages: list[int] = []
    visual_pages: list[int] = []

    for page_idx, page in enumerate(reader.pages, start=1):
        extracted = _clean_pdf_page_text(page.extract_text() or "")
        img_count = _count_non_tiny_images(page)
        if len(extracted) < 40 and img_count > 0:
            scanned_pages.append(page_idx)
            visual_pages.append(page_idx)
        elif img_count > 0:
            # Mixed text + chart/diagram/figure page — flag so visual info isn't silently missed
            visual_pages.append(page_idx)
        raw_pages.append(extracted)

    cleaned_pages, removed_lines = _strip_repeated_headers_footers(raw_pages)
    segments: list[ExtractedSegment] = []
    for page_idx, text in enumerate(cleaned_pages, start=1):
        if not text:
            continue
        lines = [line.strip() for line in text.splitlines() if line.strip()]
        heading: str | None = None
        if lines and len(lines[0]) <= 120:
            heading = lines[0]
        segments.append(
            ExtractedSegment(
                text=text,
                page_number=page_idx,
                section_heading=heading,
                metadata={
                    "source_type": "pdf",
                    "parser_engine": "pypdf_clean",
                    "boilerplate_lines_removed": removed_lines,
                    "scanned_pages_detected": scanned_pages,
                    "visual_pages_detected": visual_pages,
                },
            )
        )
    # If all pages were scanned/empty, emit metadata sentinel so caller reports exact pages
    if not segments and (scanned_pages or visual_pages):
        return [
            ExtractedSegment(
                text="",
                page_number=scanned_pages[0] if scanned_pages else 1,
                section_heading=None,
                metadata={
                    "source_type": "pdf",
                    "parser_engine": "pypdf_clean",
                    "boilerplate_lines_removed": removed_lines,
                    "scanned_pages_detected": scanned_pages,
                    "visual_pages_detected": visual_pages,
                    "metadata_only": True,
                },
            )
        ], max(page_count, 1)
    return segments, max(page_count, 1)


def parse_docx(file_path: Path) -> tuple[list[ExtractedSegment], int]:
    """Extract DOCX paragraphs and tables in TRUE document reading order."""
    doc = DocxDocument(str(file_path))
    segments: list[ExtractedSegment] = []
    current_heading = "Document Overview"
    buffer: list[str] = []
    table_idx = 0

    def _flush() -> None:
        if buffer:
            segments.append(
                ExtractedSegment(
                    text="\n".join(buffer).strip(),
                    page_number=1,
                    section_heading=current_heading,
                    metadata={"source_type": "docx"},
                )
            )
            buffer.clear()

    for child in doc.element.body.iterchildren():
        if isinstance(child, CT_P):
            para = DocxParagraph(child, doc)
            text = para.text.strip()
            if not text:
                continue
            style_name = (para.style.name if para.style else "") or ""
            if style_name.lower().startswith("heading"):
                _flush()
                current_heading = text[:200]
            else:
                buffer.append(text)
        elif isinstance(child, CT_Tbl):
            table = DocxTable(child, doc)
            table_idx += 1
            rows_text: list[str] = []
            for row in table.rows:
                # Deduplicate adjacent merged-cell XML references cleanly
                seen_cells: set[int] = set()
                cells: list[str] = []
                for cell in row.cells:
                    cid = id(cell._tc)
                    if cid in seen_cells:
                        cells.append("")
                    else:
                        seen_cells.add(cid)
                        cells.append(cell.text.strip().replace("\n", " "))
                if any(cells):
                    rows_text.append(" | ".join(cells))
            if rows_text:
                _flush()
                segments.append(
                    ExtractedSegment(
                        text="\n".join(rows_text),
                        page_number=1,
                        section_heading=f"{current_heading} (Table {table_idx})",
                        metadata={"source_type": "docx_table"},
                    )
                )

    _flush()
    return segments, 1


def parse_email_eml(file_path: Path) -> tuple[list[ExtractedSegment], int]:
    """Extract headers and clean body text from RFC-822 .eml files via stdlib."""
    raw = file_path.read_bytes()
    msg = email.message_from_bytes(raw, policy=email_policy.default)
    header_lines = [
        f"Subject: {msg.get('Subject', '')}",
        f"From: {msg.get('From', '')}",
        f"To: {msg.get('To', '')}",
        f"Date: {msg.get('Date', '')}",
    ]
    body_parts: list[str] = []
    if msg.is_multipart():
        for part in msg.walk():
            ctype = part.get_content_type()
            disp = str(part.get("Content-Disposition") or "")
            if "attachment" in disp.lower():
                continue
            if ctype == "text/plain":
                body_parts.append(str(part.get_content() or "").strip())
            elif ctype == "text/html" and not body_parts:
                stripped = _HTML_TAG_RE.sub(" ", str(part.get_content() or ""))
                body_parts.append(re.sub(r"\s+", " ", stripped).strip())
    else:
        payload = str(msg.get_content() or "").strip()
        if msg.get_content_type() == "text/html":
            payload = re.sub(r"\s+", " ", _HTML_TAG_RE.sub(" ", payload)).strip()
        body_parts.append(payload)

    combined = "\n".join(header_lines + ["", "\n\n".join(p for p in body_parts if p)]).strip()
    heading = str(msg.get("Subject") or "Email Message")[:180]
    return [
        ExtractedSegment(
            text=combined,
            page_number=1,
            section_heading=heading,
            metadata={"source_type": "eml"},
        )
    ], 1


def parse_image_placeholder(file_path: Path, file_ext: str) -> tuple[list[ExtractedSegment], int]:
    """Create metadata-only segment for standalone image uploads pending Vision extraction."""
    _ = file_path
    return [
        ExtractedSegment(
            text="",
            page_number=1,
            section_heading=f"Image ({file_ext.lstrip('.').upper()})",
            metadata={
                "source_type": "image",
                "scanned_pages_detected": [1],
                "visual_pages_detected": [1],
                "metadata_only": True,
            },
        )
    ], 1


def parse_text_or_markdown(file_path: Path, file_ext: str) -> tuple[list[ExtractedSegment], int]:
    """Extract Markdown or plain text split by section headings."""
    raw_text = _decode_text(file_path)
    lines = raw_text.splitlines()
    segments: list[ExtractedSegment] = []
    current_heading = "Overview"
    buffer: list[str] = []

    heading_re = re.compile(r"^(#{1,4})\s+(.+)$")
    section_re = re.compile(r"^(SECTION\s+\d+[^:]*:\s*.+)$", re.IGNORECASE)

    def _flush() -> None:
        joined = "\n".join(buffer).strip()
        if joined:
            segments.append(
                ExtractedSegment(
                    text=joined,
                    page_number=1,
                    section_heading=current_heading,
                    metadata={"source_type": file_ext.lstrip(".")},
                )
            )
            buffer.clear()

    for line in lines:
        stripped = line.strip()
        md_match = heading_re.match(stripped)
        sec_match = section_re.match(stripped)
        if md_match:
            _flush()
            current_heading = md_match.group(2).strip()[:200]
        elif sec_match:
            _flush()
            current_heading = sec_match.group(1).strip()[:200]
        else:
            buffer.append(line)

    _flush()
    return segments, 1


def parse_csv(file_path: Path, rows_per_segment: int = 10) -> tuple[list[ExtractedSegment], int]:
    """Extract CSV rows in bounded batches preserving column headers and row ranges."""
    text = _decode_text(file_path)
    reader = list(csv.reader(text.splitlines()))
    if not reader:
        return [], 1
    headers = reader[0]
    data_rows = reader[1:]
    if not data_rows:
        return [
            ExtractedSegment(
                text=f"Columns: {', '.join(headers)}",
                sheet_name="csv",
                row_range="header",
                section_heading="CSV Header",
            )
        ], 1

    segments: list[ExtractedSegment] = []
    for start_idx in range(0, len(data_rows), rows_per_segment):
        batch = data_rows[start_idx : start_idx + rows_per_segment]
        start_row = start_idx + 2  # 1-indexed including header row
        end_row = start_row + len(batch) - 1
        lines = [f"Columns: {' | '.join(headers)}"]
        for offset, row in enumerate(batch):
            row_num = start_row + offset
            pairs = [
                f"{headers[i] if i < len(headers) else f'col_{i}'}={val}"
                for i, val in enumerate(row)
            ]
            lines.append(f"Row {row_num}: " + ", ".join(pairs))
        segments.append(
            ExtractedSegment(
                text="\n".join(lines),
                page_number=1,
                section_heading=f"CSV Rows {start_row}-{end_row}",
                sheet_name="csv",
                row_range=f"rows {start_row}-{end_row}",
                metadata={"source_type": "csv"},
            )
        )
    return segments, 1


def parse_xlsx(file_path: Path, rows_per_segment: int = 10) -> tuple[list[ExtractedSegment], int]:
    """Extract all sheets of an XLSX workbook with sheet name and row-range provenance."""
    wb = load_workbook(filename=str(file_path), read_only=True, data_only=True)
    segments: list[ExtractedSegment] = []
    try:
        sheet_names = wb.sheetnames
        for sheet_name in sheet_names:
            ws = wb[sheet_name]
            all_rows = [
                ["" if cell is None else str(cell) for cell in row]
                for row in ws.iter_rows(values_only=True)
            ]
            non_empty = [row for row in all_rows if any(c.strip() for c in row)]
            if not non_empty:
                continue
            headers = non_empty[0]
            data_rows = non_empty[1:]
            if not data_rows:
                segments.append(
                    ExtractedSegment(
                        text=f"Sheet {sheet_name} Columns: {' | '.join(headers)}",
                        page_number=1,
                        section_heading=f"Sheet: {sheet_name}",
                        sheet_name=sheet_name,
                        row_range="row 1",
                        metadata={"source_type": "xlsx"},
                    )
                )
                continue

            for start_idx in range(0, len(data_rows), rows_per_segment):
                batch = data_rows[start_idx : start_idx + rows_per_segment]
                start_row = start_idx + 2
                end_row = start_row + len(batch) - 1
                lines = [f"Sheet {sheet_name} | Columns: {' | '.join(headers)}"]
                for offset, row in enumerate(batch):
                    row_num = start_row + offset
                    pairs = [
                        f"{headers[i] if i < len(headers) else f'col_{i}'}={val}"
                        for i, val in enumerate(row)
                    ]
                    lines.append(f"Row {row_num}: " + ", ".join(pairs))
                segments.append(
                    ExtractedSegment(
                        text="\n".join(lines),
                        page_number=1,
                        section_heading=f"Sheet: {sheet_name}",
                        sheet_name=sheet_name,
                        row_range=f"rows {start_row}-{end_row}",
                        metadata={"source_type": "xlsx"},
                    )
                )
        return segments, max(len(sheet_names), 1)
    finally:
        wb.close()


def parse_document_file(file_path: Path, file_ext: str) -> tuple[list[ExtractedSegment], int]:
    """Dispatch document extraction by normalized file extension."""
    ext = file_ext.lower()
    if ext == ".pdf":
        return parse_pdf(file_path)
    if ext == ".docx":
        return parse_docx(file_path)
    if ext in {".txt", ".md"}:
        return parse_text_or_markdown(file_path, ext)
    if ext == ".csv":
        return parse_csv(file_path)
    if ext == ".xlsx":
        return parse_xlsx(file_path)
    if ext == ".eml":
        return parse_email_eml(file_path)
    if ext in _IMAGE_EXTS:
        return parse_image_placeholder(file_path, ext)
    raise ValueError(f"Unsupported file extension: {ext}")
