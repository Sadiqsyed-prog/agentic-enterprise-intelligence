"""Generate genuine binary PDF, DOCX, and XLSX synthetic sample fixtures."""

import csv
from pathlib import Path

from docx import Document as DocxDocument
from openpyxl import Workbook
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas

REPO_ROOT = Path(__file__).resolve().parents[2]
SAMPLE_DOCS_DIR = REPO_ROOT / "_reference" / "sample_data" / "documents"
SAMPLE_DATA_DIR = REPO_ROOT / "_reference" / "sample_data" / "datasets"


def generate_pdf() -> Path:
    pdf_path = SAMPLE_DOCS_DIR / "04_fy2025_annual_financial_review.pdf"
    c = canvas.Canvas(str(pdf_path), pagesize=letter)

    # Page 1
    c.setFont("Helvetica-Bold", 15)
    c.drawString(54, 740, "[SYNTHETIC SAMPLE DATA] ApexCloud & RetailOps FY2025 Annual Review")
    c.setFont("Helvetica", 11)
    page1_lines = [
        "Classification: Synthetic Academic Demonstration Artifact (Batch CS20)",
        "Prepared by: Office of Strategic Finance & Enterprise Architecture",
        "",
        "Executive Highlights:",
        "1. Total completed net revenue across FY2025 (Q1-Q4) reached $389,250 USD.",
        "2. Q4 FY2025 delivered the strongest quarterly completed net revenue at $153,950 USD,",
        "   driven by Enterprise Cloud Sales and Boreal Retail Group expansion.",
        "3. HybridRAG Knowledge Engine (AC-RAG-200) accounted for more than half of completed",
        "   enterprise license revenue, establishing it as our core growth engine entering 2026.",
        "4. One FY2025 order (#1009, Northstar Health Systems, $20,400 net) was refunded in Q3",
        "   following a deployment scope adjustment and is excluded from recognized net revenue.",
    ]
    y = 705
    for line in page1_lines:
        c.drawString(54, y, line)
        y -= 18
    c.showPage()

    # Page 2
    c.setFont("Helvetica-Bold", 14)
    c.drawString(54, 740, "Section 2: Regional Mix & Governance Controls")
    c.setFont("Helvetica", 11)
    page2_lines = [
        "Regional Performance Summary:",
        "- APAC leads regional revenue via Meridian FinTech Ltd and Vindhya Telecom.",
        "- North America enterprise healthcare and energy contracts exhibit high ACV (> $100,000).",
        "- Europe expansion continues with Boreal Retail Group and Rhine Precision GmbH.",
        "",
        "Compliance & Cost Efficiency Controls:",
        "- Enterprise analytics queries must execute strictly under read-only SQL roles.",
        "- Department budgets for FY2026 total $1,355,000 USD across 59 total headcount.",
    ]
    y = 705
    for line in page2_lines:
        c.drawString(54, y, line)
        y -= 18
    c.save()
    return pdf_path


def generate_docx() -> Path:
    docx_path = SAMPLE_DOCS_DIR / "05_product_roadmap_and_architecture_brief.docx"
    doc = DocxDocument()
    doc.add_heading("[SYNTHETIC SAMPLE DATA] ApexCloud FY2026 Product Roadmap", level=1)
    doc.add_paragraph(
        "This synthetic product brief summarizes planned FY2026 enhancements across the "
        "ApexCore Enterprise Suite, HybridRAG Knowledge Engine, and SafeQuery Governance Pack."
    )
    doc.add_heading("Hybrid Retrieval Roadmap", level=2)
    doc.add_paragraph(
        "HybridRAG Knowledge Engine combines 384-dimensional semantic embeddings with BM25 "
        "lexical scoring via Reciprocal Rank Fusion (RRF). Target retrieval latency on mid-tier "
        "workstation GPUs (6 GB VRAM) or CPU fallback is under 350 milliseconds per query."
    )
    doc.add_heading("SafeQuery Governance Commitments", level=2)
    doc.add_paragraph(
        "All structured NL-to-SQL operations pass through sqlglot AST inspection before touching "
        "read-only database connections. Write operations, DDL commands, system catalog lookups, "
        "and wildcard SELECT * projections without aggregate wrappers are unconditionally denied."
    )
    doc.save(str(docx_path))
    return docx_path


def generate_xlsx() -> Path:
    xlsx_path = SAMPLE_DATA_DIR / "enterprise_summary.xlsx"
    wb = Workbook()
    # Replace default sheet with departments & products & quarterly summary
    ws_dept = wb.active
    ws_dept.title = "Departments"
    with (SAMPLE_DATA_DIR / "departments.csv").open("r", encoding="utf-8", newline="") as f:
        for row in csv.reader(f):
            ws_dept.append(row)

    ws_prod = wb.create_sheet(title="Products")
    with (SAMPLE_DATA_DIR / "products.csv").open("r", encoding="utf-8", newline="") as f:
        for row in csv.reader(f):
            ws_prod.append(row)

    ws_q = wb.create_sheet(title="Quarterly_Summary")
    ws_q.append(["quarter", "completed_orders", "completed_net_revenue_usd", "notes"])
    ws_q.append(["2025-Q1", 3, 82400, "Strong start across APAC, NA, Europe"])
    ws_q.append(["2025-Q2", 3, 101550, "Solstice Energy onboarding"])
    ws_q.append(["2025-Q3", 2, 51350, "Excludes 1 refunded order (#1009)"])
    ws_q.append(["2025-Q4", 4, 153950, "Peak FY2025 quarter"])
    ws_q.append(["2026-Q1", 4, 151400, "Excludes 1 pending order (#1018)"])

    wb.save(str(xlsx_path))
    return xlsx_path


if __name__ == "__main__":
    SAMPLE_DOCS_DIR.mkdir(parents=True, exist_ok=True)
    SAMPLE_DATA_DIR.mkdir(parents=True, exist_ok=True)
    print("Generated:", generate_pdf())
    print("Generated:", generate_docx())
    print("Generated:", generate_xlsx())
