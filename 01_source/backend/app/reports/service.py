"""PDF (ReportLab) and CSV generation for grounded answers and analytics tables."""

import csv
import io
from datetime import UTC, datetime
from textwrap import wrap
from typing import Any

from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas


def build_csv_bytes(
    *,
    title: str,
    question: str | None,
    grounding_status: str | None,
    answer: str | None,
    citations: list[dict[str, Any]],
    columns: list[str],
    rows: list[dict[str, Any]],
) -> bytes:
    """Serialize tabular analytics rows or citation-backed Q&A summary to UTF-8 CSV."""
    buf = io.StringIO()
    writer = csv.writer(buf)

    if rows and columns:
        writer.writerow(columns)
        for row in rows:
            writer.writerow([row.get(col, "") for col in columns])
    else:
        writer.writerow(["section", "id", "source", "location", "content"])
        writer.writerow(["metadata", "title", "system", "", title])
        if question:
            writer.writerow(["metadata", "question", "user", "", question])
        if grounding_status:
            writer.writerow(
                ["metadata", "grounding_status", "citation_validator", "", grounding_status]
            )
        if answer:
            writer.writerow(["answer", "response", "synthesizer", "", answer.replace("\n", " ")])
        for cit in citations:
            cid = cit.get("citation_id", "")
            src = cit.get("document_name") or ", ".join(cit.get("table_names") or []) or "sql"
            loc_parts = []
            if cit.get("page_number"):
                loc_parts.append(f"p.{cit['page_number']}")
            if cit.get("section_heading"):
                loc_parts.append(str(cit["section_heading"]))
            if cit.get("row_range"):
                loc_parts.append(str(cit["row_range"]))
            writer.writerow(
                ["citation", cid, src, " | ".join(loc_parts), str(cit.get("excerpt", ""))]
            )

    return buf.getvalue().encode("utf-8-sig")


def build_pdf_bytes(
    *,
    title: str,
    question: str | None,
    grounding_status: str | None,
    answer: str | None,
    citations: list[dict[str, Any]],
    columns: list[str],
    rows: list[dict[str, Any]],
    generated_sql: str | None,
) -> bytes:
    """Render a wrapped multi-page executive PDF report using ReportLab."""
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=letter)
    page_width, page_height = letter
    margin_x = 48
    y = float(page_height) - 52.0
    footer_text = (
        "ApexCloud Intelligence | Grounded Enterprise Knowledge & Analytics Report"
    )

    def _new_page() -> float:
        c.showPage()
        c.setFont("Helvetica", 9)
        c.drawString(margin_x, 28, footer_text)
        return float(page_height) - 52.0

    def _draw_wrapped(
        text: str, *, font: str = "Helvetica", size: int = 10, width: int = 88
    ) -> None:
        nonlocal y
        c.setFont(font, size)
        for raw_line in text.splitlines() or [""]:
            clean = raw_line.replace("**", "").replace("### ", "")
            wrapped = wrap(clean, width=width) or [""]
            for line in wrapped:
                if y < 56:
                    y = _new_page()
                    c.setFont(font, size)
                c.drawString(margin_x, y, line)
                y -= size + 4

    # Header
    _draw_wrapped(title, font="Helvetica-Bold", size=14, width=68)
    y -= 2
    ts = datetime.now(UTC).strftime("%Y-%m-%d %H:%M UTC")
    _draw_wrapped(
        f"Generated: {ts} | Grounding Status: {grounding_status or 'n/a'}",
        font="Helvetica",
        size=9,
        width=92,
    )
    y -= 6

    if question:
        _draw_wrapped("Query:", font="Helvetica-Bold", size=11)
        _draw_wrapped(question, font="Helvetica", size=10)
        y -= 6

    if answer:
        _draw_wrapped("Grounded Response:", font="Helvetica-Bold", size=11)
        _draw_wrapped(answer, font="Helvetica", size=10)
        y -= 6

    if generated_sql:
        _draw_wrapped("Validated Read-Only SQL:", font="Helvetica-Bold", size=11)
        _draw_wrapped(generated_sql, font="Courier", size=8, width=96)
        y -= 6

    if rows and columns:
        _draw_wrapped(
            f"Structured Result Preview ({len(rows)} row(s)):",
            font="Helvetica-Bold",
            size=11,
        )
        _draw_wrapped(" | ".join(columns[:6]), font="Helvetica-Bold", size=8, width=105)
        for row in rows[:25]:
            line = " | ".join(str(row.get(col, "")) for col in columns[:6])
            _draw_wrapped(line, font="Courier", size=8, width=105)
        y -= 6

    if citations:
        _draw_wrapped("Verified Evidence Citations:", font="Helvetica-Bold", size=11)
        for cit in citations:
            cid = cit.get("citation_id", "?")
            if cit.get("source_type") == "document":
                src = cit.get("document_name", "document")
                meta = []
                if cit.get("page_number"):
                    meta.append(f"p.{cit['page_number']}")
                if cit.get("section_heading"):
                    meta.append(str(cit["section_heading"]))
                if cit.get("row_range"):
                    meta.append(str(cit["row_range"]))
                header = f"[{cid}] {src} ({' | '.join(meta)})"
            else:
                header = f"[{cid}] SQL Tables: {', '.join(cit.get('table_names') or [])}"
            _draw_wrapped(header, font="Helvetica-Bold", size=9, width=92)
            _draw_wrapped(str(cit.get("excerpt", "")), font="Helvetica", size=9, width=92)
            y -= 2

    c.setFont("Helvetica", 9)
    c.drawString(
        margin_x,
        28,
        footer_text,
    )
    c.save()
    return buf.getvalue()
