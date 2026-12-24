"""Metadata-aware parsers for PDF, DOCX, TXT, Markdown, CSV, and XLSX documents."""

import csv
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from docx import Document as DocxDocument
from openpyxl import load_workbook
from pypdf import PdfReader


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
    elif ext in {".txt", ".md", ".csv"}:
        if b"\x00" in raw_bytes[:4096]:
            raise ValueError(f"Binary null bytes detected in text file {ext}.")
        try:
            raw_bytes.decode("utf-8")
        except UnicodeDecodeError:
            try:
                raw_bytes.decode("cp1252")
            except UnicodeDecodeError as exc:
                raise ValueError(f"Unable to decode {ext} file as UTF-8 or Windows-1252.") from exc


def _decode_text(file_path: Path) -> str:
    raw = file_path.read_bytes()
    try:
        return raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        return raw.decode("cp1252", errors="replace")


def parse_pdf(file_path: Path) -> tuple[list[ExtractedSegment], int]:
    """Extract text per PDF page preserving page_number and inferred headings."""
    reader = PdfReader(str(file_path))
    segments: list[ExtractedSegment] = []
    page_count = len(reader.pages)

    for page_idx, page in enumerate(reader.pages, start=1):
        text = (page.extract_text() or "").strip()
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
                metadata={"source_type": "pdf"},
            )
        )
    return segments, max(page_count, 1)


def parse_docx(file_path: Path) -> tuple[list[ExtractedSegment], int]:
    """Extract paragraphs and tables from DOCX grouped by heading sections."""
    doc = DocxDocument(str(file_path))
    segments: list[ExtractedSegment] = []
    current_heading = "Document Overview"
    buffer: list[str] = []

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

    for para in doc.paragraphs:
        text = para.text.strip()
        if not text:
            continue
        style_name = (para.style.name if para.style else "") or ""
        if style_name.lower().startswith("heading"):
            _flush()
            current_heading = text[:200]
        else:
            buffer.append(text)

    for table_idx, table in enumerate(doc.tables, start=1):
        rows_text = []
        for row in table.rows:
            cells = [cell.text.strip().replace("\n", " ") for cell in row.cells]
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
    raise ValueError(f"Unsupported file extension: {ext}")
