"""Deterministic citation verification and anti-fabrication guard."""

import re
from dataclasses import dataclass, field
from typing import Any

_CITATION_TAG_RE = re.compile(r"\[(C\d+|SQL\d+)\]")


@dataclass
class CitationValidationReport:
    """Verified answer text, filtered citations, and grounding tier."""

    verified_answer: str
    grounding_status: str  # "grounded" | "partially_grounded" | "insufficient_evidence" | "refused"
    valid_citations_used: list[str] = field(default_factory=list)
    stripped_fabricated_tags: list[str] = field(default_factory=list)


def validate_answer_citations(
    *,
    answer_text: str,
    available_citations: list[dict[str, Any]],
    refused: bool = False,
    route_mode: str = "doc_qa",
    sql_result: dict[str, Any] | None = None,
) -> CitationValidationReport:
    """Verify every inline [C*] / [SQL*] tag exists in the actual retrieved context."""
    if refused:
        return CitationValidationReport(
            verified_answer=answer_text,
            grounding_status="refused",
        )

    valid_ids = {str(c["citation_id"]) for c in available_citations}
    found_tags = _CITATION_TAG_RE.findall(answer_text)
    stripped: list[str] = []
    verified_text = answer_text

    for tag in dict.fromkeys(found_tags):
        if tag not in valid_ids:
            stripped.append(tag)
            verified_text = verified_text.replace(f"[{tag}]", "[UNVERIFIED-CITATION-REMOVED]")

    used_valid = [tag for tag in dict.fromkeys(found_tags) if tag in valid_ids]

    if not available_citations:
        return CitationValidationReport(
            verified_answer=verified_text,
            grounding_status="insufficient_evidence",
            valid_citations_used=[],
            stripped_fabricated_tags=stripped,
        )

    lowered = verified_text.lower()
    if "insufficient evidence" in lowered and not used_valid:
        return CitationValidationReport(
            verified_answer=verified_text,
            grounding_status="insufficient_evidence",
            valid_citations_used=used_valid,
            stripped_fabricated_tags=stripped,
        )

    if stripped:
        return CitationValidationReport(
            verified_answer=verified_text,
            grounding_status="partially_grounded",
            valid_citations_used=used_valid,
            stripped_fabricated_tags=stripped,
        )

    if route_mode == "hybrid":
        has_doc = any(c["source_type"] == "document" for c in available_citations)
        has_sql = bool(sql_result and sql_result.get("status") == "executed")
        if not (has_doc and has_sql):
            return CitationValidationReport(
                verified_answer=verified_text,
                grounding_status="partially_grounded",
                valid_citations_used=used_valid,
            )

    if not used_valid:
        return CitationValidationReport(
            verified_answer=verified_text,
            grounding_status="partially_grounded",
            valid_citations_used=[],
        )

    return CitationValidationReport(
        verified_answer=verified_text,
        grounding_status="grounded",
        valid_citations_used=used_valid,
    )
