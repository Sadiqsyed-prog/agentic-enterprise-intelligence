"""Unit tests for token estimation, PDF boilerplate cleanup, and RAG context compression."""

from app.ingestion.parsers import _clean_pdf_page_text, _strip_repeated_headers_footers
from app.retrieval.tokens import build_compressed_context, estimate_tokens


def test_estimate_tokens_closer_than_word_count() -> None:
    sample = "FY2025 net revenue reached $389,250 USD on order #1009 (AC-RAG-200)."
    toks = estimate_tokens(sample)
    words = len(sample.split())
    assert toks > words
    assert 14 <= toks <= 30


def test_pdf_header_footer_stripping_and_page_cleanup() -> None:
    raw_pages = [
        _clean_pdf_page_text(
            "Confidential - Internal Use Only\nPage 1 of 4\nRevenue rose to $389,250 in Q4.\nFooter Co."
        ),
        _clean_pdf_page_text(
            "Confidential - Internal Use Only\nPage 2 of 4\nNet profit margin hit 24.5%.\nFooter Co."
        ),
        _clean_pdf_page_text(
            "Confidential - Internal Use Only\nPage 3 of 4\nAPAC led regional sales.\nFooter Co."
        ),
        _clean_pdf_page_text(
            "Confidential - Internal Use Only\nPage 4 of 4\nSoft hy-\nphen repaired cleanly.\nFooter Co."
        ),
    ]
    cleaned, removed = _strip_repeated_headers_footers(raw_pages)
    assert removed >= 8
    assert all("Confidential - Internal Use Only" not in p for p in cleaned)
    assert all("Footer Co." not in p for p in cleaned)
    assert "hyphen repaired cleanly." in cleaned[3]
    assert "Page 1 of 4" not in cleaned[0]


def test_context_compression_saves_tokens_and_preserves_key_facts() -> None:
    filler = " ".join(
        f"Unrelated background administrative paragraph sentence number {i} describing generic office routines."
        for i in range(1, 20)
    )
    citations = [
        {
            "citation_id": "C1",
            "source_type": "document",
            "document_name": "annual_review.pdf",
            "page_number": 1,
            "section_heading": "Highlights",
            "score": 0.92,
            "excerpt": "Short",
            "excerpt_full": (
                f"{filler}\n"
                "Total completed net revenue across FY2025 reached $389,250 USD.\n"
                "Order #1009 was refunded in Q3 ($20,400 net)."
            ),
        },
        {
            "citation_id": "C2",
            "source_type": "document",
            "document_name": "policy.txt",
            "page_number": 1,
            "section_heading": "Policy",
            "score": 0.85,
            "excerpt": "Short",
            "excerpt_full": f"{filler}\nKeep SQL strictly read-only.",
        },
        {
            "citation_id": "C3",
            "source_type": "document",
            "document_name": "irrelevant_tail.pdf",
            "page_number": 5,
            "section_heading": "Appendix",
            "score": 0.12,
            "excerpt": "Tail",
            "excerpt_full": f"Completely unrelated appendix notes. {filler}",
        },
    ]

    result = build_compressed_context(
        query="What was FY2025 net revenue and which order was refunded?",
        citations=citations,
        sql_result=None,
        format_provenance_fn=lambda c: f"{c['document_name']} | p.{c['page_number']}",
        max_context_tokens=260,
        compress=True,
        min_score_ratio=0.35,
    )

    joined = "\n".join(result.context_blocks)
    assert "$389,250" in joined
    assert "#1009" in joined
    assert result.chunks_kept == 2  # C3 tail dropped cleanly
    assert result.tokens_saved > 0
    assert result.savings_pct >= 50.0
    assert result.sent_context_tokens <= result.budget_limit
