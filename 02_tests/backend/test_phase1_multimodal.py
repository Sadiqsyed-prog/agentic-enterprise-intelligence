"""Phase 1 tests: DOCX reading order, EML/image safety, SHA-256 dedup, and Gemini Vision gate."""

import io
from pathlib import Path
from unittest.mock import patch

import pytest
from app.core.config import get_settings
from app.ingestion.parsers import parse_docx, parse_email_eml, validate_magic_bytes
from app.ingestion.vision import _split_marked_pages, extract_visual_pdf_pages
from conftest import auth_headers, login_token
from docx import Document as DocxDocument
from fastapi.testclient import TestClient
from PIL import Image


def test_parse_docx_preserves_true_paragraph_and_table_order(tmp_path: Path) -> None:
    path = tmp_path / "ordered.docx"
    doc = DocxDocument()
    doc.add_heading("Section Alpha", level=1)
    tbl1 = doc.add_table(rows=2, cols=2)
    tbl1.cell(0, 0).text = "Metric"
    tbl1.cell(0, 1).text = "Q1"
    tbl1.cell(1, 0).text = "Sales"
    tbl1.cell(1, 1).text = "$100"
    doc.add_heading("Section Beta", level=1)
    doc.add_paragraph("Closing summary line.")
    doc.save(str(path))

    segments, _ = parse_docx(path)
    assert len(segments) >= 2
    assert segments[0].section_heading == "Section Alpha (Table 1)"
    assert "$100" in segments[0].text
    assert segments[1].section_heading == "Section Beta"
    assert "Closing summary line." in segments[1].text


def test_email_eml_parsing_and_image_validation(tmp_path: Path) -> None:
    eml_path = tmp_path / "memo.eml"
    eml_path.write_text(
        "From: alice@example.com\n"
        "To: bob@example.com\n"
        "Subject: Q4 Budget Approval\n"
        "Content-Type: text/plain; charset=utf-8\n\n"
        "Approved $45,000 for APAC rollout.",
        encoding="utf-8",
    )
    segs, _ = parse_email_eml(eml_path)
    assert len(segs) == 1
    assert "Q4 Budget Approval" in (segs[0].section_heading or "")
    assert "$45,000" in segs[0].text

    # Valid tiny PNG passes; spoofed PNG fails
    buf = io.BytesIO()
    Image.new("RGB", (64, 64), (37, 99, 235)).save(buf, format="PNG")
    validate_magic_bytes(buf.getvalue(), ".png")

    with pytest.raises(ValueError, match="Invalid|corrupted|match"):
        validate_magic_bytes(b"not a png at all", ".png")


def test_duplicate_upload_rejected_with_409(client: TestClient) -> None:
    token = login_token(client, "analyst@aei-demo.org", "AnalystDemo!2026")
    payload = b"Unique enterprise policy content for sha256 dedup test 987654."
    r1 = client.post(
        "/api/v1/documents/upload",
        headers=auth_headers(token),
        files={"file": ("dedup_a.txt", payload, "text/plain")},
    )
    assert r1.status_code == 201, r1.text
    doc_id = r1.json()["id"]

    r2 = client.post(
        "/api/v1/documents/upload",
        headers=auth_headers(token),
        files={"file": ("dedup_b.txt", payload, "text/plain")},
    )
    assert r2.status_code == 409
    assert "Duplicate file" in r2.json()["detail"]

    # Clean up
    client.delete(f"/api/v1/documents/{doc_id}", headers=auth_headers(token))


def test_vision_privacy_gate_and_page_marker_split(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    # Default must refuse external calls
    monkeypatch.setenv("VISION_PROVIDER", "disabled")
    monkeypatch.setenv("ALLOW_EXTERNAL_VISION_EGRESS", "false")
    get_settings.cache_clear()
    res = extract_visual_pdf_pages(tmp_path / "missing.pdf", [2])
    assert res.status == "disabled"

    # Even with provider=gemini, egress=false must block
    monkeypatch.setenv("VISION_PROVIDER", "gemini")
    monkeypatch.setenv("ALLOW_EXTERNAL_VISION_EGRESS", "false")
    monkeypatch.setenv("GEMINI_API_KEY", "test-key-not-real")
    get_settings.cache_clear()
    res2 = extract_visual_pdf_pages(tmp_path / "missing.pdf", [2])
    assert res2.status == "skipped_no_egress"

    # Test [PAGE N] parser cleanly
    parsed = _split_marked_pages(
        "[PAGE 2]\nChart revenue peaked at $120k.\n\n[PAGE 5]\n| Region | Rev |\n| APAC | $90k |",
        [2, 5],
    )
    assert 2 in parsed and "$120k" in parsed[2]
    assert 5 in parsed and "APAC" in parsed[5]

    # Reset settings cache and test mocked single-key Gemini call
    monkeypatch.setenv("ALLOW_EXTERNAL_VISION_EGRESS", "true")
    get_settings.cache_clear()
    with (
        patch("app.ingestion.vision._slice_pdf_pages", return_value=b"%PDF-1.4 mock"),
        patch(
            "app.ingestion.vision._call_gemini_inline",
            return_value=("[PAGE 2]\nScanned total $50k.", 320, 42, 362),
        ) as mock_call,
    ):
        res3 = extract_visual_pdf_pages(tmp_path / "doc.pdf", [2])
    assert mock_call.called
    assert res3.status == "completed"
    assert res3.total_tokens == 362
    assert res3.page_texts[2] == "Scanned total $50k."

    # Restore clean settings cache for subsequent tests
    monkeypatch.delenv("VISION_PROVIDER", raising=False)
    monkeypatch.delenv("ALLOW_EXTERNAL_VISION_EGRESS", raising=False)
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    get_settings.cache_clear()


def test_image_upload_returns_structured_422_when_vision_disabled(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("ALLOWED_UPLOAD_EXTENSIONS", ".pdf,.docx,.txt,.md,.csv,.xlsx,.eml,.png")
    monkeypatch.setenv("VISION_PROVIDER", "disabled")
    get_settings.cache_clear()
    token = login_token(client, "analyst@aei-demo.org", "AnalystDemo!2026")
    buf = io.BytesIO()
    Image.new("RGB", (120, 120), (240, 240, 240)).save(buf, format="PNG")
    resp = client.post(
        "/api/v1/documents/upload",
        headers=auth_headers(token),
        files={"file": ("scan_receipt.png", buf.getvalue(), "image/png")},
    )
    assert resp.status_code == 422
    detail = resp.json()["detail"]
    assert isinstance(detail, dict)
    assert detail["scanned_pages_detected"] == [1]
    assert detail["vision_status"] == "disabled"
    monkeypatch.delenv("ALLOWED_UPLOAD_EXTENSIONS", raising=False)
    monkeypatch.delenv("VISION_PROVIDER", raising=False)
    get_settings.cache_clear()


def test_auto_route_sends_fiscal_refund_narrative_to_hybrid() -> None:
    from app.agents.graph import _classify_auto_route

    q = "Which FY2025 order was refunded in Q3 and what was total FY2025 completed net revenue?"
    assert _classify_auto_route(q) == "hybrid"
    assert _classify_auto_route("Show completed net revenue by region") == "analytics_sql"
