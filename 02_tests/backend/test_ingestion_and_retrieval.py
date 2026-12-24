"""Phase 3 tests: multi-format ingestion, validation, RBAC, and hybrid RAG retrieval."""

from pathlib import Path

from conftest import auth_headers, login_token
from fastapi.testclient import TestClient

REPO_ROOT = Path(__file__).resolve().parents[2]
SAMPLE_DOCS = REPO_ROOT / "_reference" / "sample_data" / "documents"
SAMPLE_DATA = REPO_ROOT / "_reference" / "sample_data" / "datasets"


def test_demo_documents_seeded_across_all_formats(client: TestClient) -> None:
    viewer_token = login_token(client, "viewer@aei-demo.org", "ViewerDemo!2026")
    resp = client.get("/api/v1/documents", headers=auth_headers(viewer_token))
    assert resp.status_code == 200
    docs = resp.json()
    filenames = {d["filename"] for d in docs}
    assert "01_fy2026_q1_executive_strategy_memo.md" in filenames
    assert "02_enterprise_data_governance_and_ai_policy.txt" in filenames
    assert "03_customer_support_sla_handbook.md" in filenames
    assert "04_fy2025_annual_financial_review.pdf" in filenames
    assert "05_product_roadmap_and_architecture_brief.docx" in filenames
    assert "enterprise_summary.xlsx" in filenames


def test_upload_validation_and_rbac(client: TestClient) -> None:
    viewer_token = login_token(client, "viewer@aei-demo.org", "ViewerDemo!2026")
    analyst_token = login_token(client, "analyst@aei-demo.org", "AnalystDemo!2026")

    # Viewer forbidden from uploading
    deny_resp = client.post(
        "/api/v1/documents/upload",
        headers=auth_headers(viewer_token),
        files={"file": ("note.txt", b"hello enterprise", "text/plain")},
    )
    assert deny_resp.status_code == 403

    # Disallowed extension rejected
    bad_ext = client.post(
        "/api/v1/documents/upload",
        headers=auth_headers(analyst_token),
        files={"file": ("malware.exe", b"MZ...", "application/octet-stream")},
    )
    assert bad_ext.status_code == 400

    # Spoofed PDF magic bytes rejected
    spoof_pdf = client.post(
        "/api/v1/documents/upload",
        headers=auth_headers(analyst_token),
        files={"file": ("fake.pdf", b"not actually a pdf", "application/pdf")},
    )
    assert spoof_pdf.status_code == 400

    # Valid CSV upload succeeds and preserves row provenance
    csv_bytes = (SAMPLE_DATA / "departments.csv").read_bytes()
    ok_resp = client.post(
        "/api/v1/documents/upload",
        headers=auth_headers(analyst_token),
        files={"file": ("departments_copy.csv", csv_bytes, "text/csv")},
    )
    assert ok_resp.status_code == 201, ok_resp.text
    doc = ok_resp.json()
    assert doc["chunk_count"] >= 1

    chunks_resp = client.get(
        f"/api/v1/documents/{doc['id']}/chunks",
        headers=auth_headers(analyst_token),
    )
    assert chunks_resp.status_code == 200
    chunks = chunks_resp.json()
    assert chunks[0]["sheet_name"] == "csv"
    assert chunks[0]["row_range"] is not None

    # Delete succeeds for uploading analyst
    del_resp = client.delete(
        f"/api/v1/documents/{doc['id']}",
        headers=auth_headers(analyst_token),
    )
    assert del_resp.status_code == 204


def test_hybrid_search_returns_provenance_for_pdf_docx_md_xlsx(client: TestClient) -> None:
    viewer_token = login_token(client, "viewer@aei-demo.org", "ViewerDemo!2026")

    # Query targeting strategy memo + PDF
    resp1 = client.post(
        "/api/v1/documents/search",
        headers=auth_headers(viewer_token),
        json={"query": "maximum discount percent VP Finance approval", "top_k": 5},
    )
    assert resp1.status_code == 200
    hits1 = resp1.json()
    assert len(hits1) >= 1
    assert any("15%" in h["content"] for h in hits1)
    assert any(h["document_name"] == "01_fy2026_q1_executive_strategy_memo.md" for h in hits1)

    # Query targeting PDF page 2
    resp_pdf = client.post(
        "/api/v1/documents/search",
        headers=auth_headers(viewer_token),
        json={"query": "FY2025 total completed net revenue 389,250 refunded", "top_k": 5},
    )
    assert resp_pdf.status_code == 200
    hits_pdf = resp_pdf.json()
    assert any(
        h["document_name"] == "04_fy2025_annual_financial_review.pdf" and h["page_number"] == 1
        for h in hits_pdf
    )

    # Query targeting DOCX
    resp_docx = client.post(
        "/api/v1/documents/search",
        headers=auth_headers(viewer_token),
        json={"query": "sqlglot AST inspection SafeQuery Governance Commitments", "top_k": 5},
    )
    assert resp_docx.status_code == 200
    hits_docx = resp_docx.json()
    assert any(
        h["document_name"] == "05_product_roadmap_and_architecture_brief.docx"
        for h in hits_docx
    )

    # Out-of-corpus query returns empty rather than spurious irrelevant matches
    resp_ooc = client.post(
        "/api/v1/documents/search",
        headers=auth_headers(viewer_token),
        json={"query": "QuantumWidget Martian colony orbital fusion pricing", "top_k": 5},
    )
    assert resp_ooc.status_code == 200
    assert resp_ooc.json() == []
