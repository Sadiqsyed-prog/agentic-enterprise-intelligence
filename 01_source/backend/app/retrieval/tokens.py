"""Token estimation, score-threshold pruning, and extractive context compression."""

from __future__ import annotations

import importlib.util
import logging
import re
from dataclasses import dataclass
from functools import lru_cache
from typing import Any

from app.retrieval.reranker import content_terms

logger = logging.getLogger(__name__)

_WORD_NUM_RE = re.compile(r"[A-Za-z]+|\d+(?:[.,:/-]\d+)*|[^\sA-Za-z\d]")
_SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?])\s+|\n+")
_NUMBER_OR_CODE_RE = re.compile(r"(\$?\d[\d,./%-]*|[A-Z]{2,}-\d+|#\d+)")
_TABLE_ROW_RE = re.compile(r"^\s*\|.+\|\s*$")


@lru_cache(maxsize=1)
def _get_tiktoken_encoder() -> Any | None:
    if importlib.util.find_spec("tiktoken") is None:
        return None
    try:
        import tiktoken

        return tiktoken.get_encoding("cl100k_base")
    except Exception:
        return None


def tokenizer_mode() -> str:
    """Return active tokenizer backend name."""
    return "tiktoken" if _get_tiktoken_encoder() is not None else "calibrated_heuristic"


def estimate_tokens(text: str) -> int:
    """Estimate LLM tokens accurately via tiktoken when installed or BPE-calibrated heuristic."""
    if not text:
        return 0
    enc = _get_tiktoken_encoder()
    if enc is not None:
        try:
            return len(enc.encode(text))
        except Exception as exc:
            logger.debug("tiktoken encode failed; falling back to heuristic: %s", exc)

    # Calibrated BPE approximation: accounts for punctuation, digits, codes, and subwords.
    parts = _WORD_NUM_RE.findall(text)
    total = 0.0
    for tok in parts:
        length = len(tok)
        if tok.isdigit() or any(ch.isdigit() for ch in tok):
            total += max(1.0, length / 2.6)
        elif tok.isalpha():
            total += 1.0 if length <= 5 else (1.35 if length <= 9 else length / 4.2)
        else:
            total += 0.85
    return max(1, int(round(total)))


@dataclass
class CompressionResult:
    """Compressed evidence context plus exact before/after token telemetry."""

    context_blocks: list[str]
    raw_context_tokens: int
    sent_context_tokens: int
    tokens_saved: int
    savings_pct: float
    chunks_raw: int
    chunks_kept: int
    budget_limit: int


def _is_structured_block(text: str, section_heading: str) -> bool:
    if section_heading.startswith("Sheet Aggregation:"):
        return True
    lines = [ln for ln in text.splitlines() if ln.strip()]
    if not lines:
        return False
    table_lines = sum(1 for ln in lines if _TABLE_ROW_RE.match(ln))
    return table_lines >= max(2, int(len(lines) * 0.5))


def _compress_passage(text: str, query: str, target_tokens: int) -> str:
    """Extract highest-relevance sentences + neighbor context preserving numeric codes and order."""
    if estimate_tokens(text) <= target_tokens:
        return text.strip()

    raw_lines = [s.strip() for s in _SENTENCE_SPLIT_RE.split(text) if s.strip()]
    if len(raw_lines) <= 2:
        # Hard-bound single massive line cleanly on whitespace boundary
        max_chars = max(120, int(target_tokens * 3.6))
        return text[:max_chars].rsplit(" ", 1)[0].strip() + "..."

    q_terms = set(content_terms(query))
    q_codes = {m.group(0).lower() for m in _NUMBER_OR_CODE_RE.finditer(query)}

    scored: list[tuple[float, int]] = []
    for idx, sent in enumerate(raw_lines):
        s_terms = set(content_terms(sent))
        overlap = float(len(q_terms & s_terms))
        # Bonus for explicit numbers/IDs/SKUs matching the query and heading/lead lines
        code_hits = sum(1 for c in q_codes if c in sent.lower()) * 2.5
        numeric_fact = 0.35 if _NUMBER_OR_CODE_RE.search(sent) else 0.0
        lead_bonus = 0.45 if idx == 0 else 0.0
        scored.append((overlap + code_hits + numeric_fact + lead_bonus, idx))

    scored.sort(key=lambda item: (-item[0], item[1]))
    chosen_idxs: set[int] = set()
    used_tokens = 0

    for _score, idx in scored:
        if idx in chosen_idxs:
            continue
        cost = estimate_tokens(raw_lines[idx])
        if chosen_idxs and used_tokens + cost > target_tokens:
            continue
        chosen_idxs.add(idx)
        used_tokens += cost
        # Preserve immediate previous line when it carries header/context label ending in ':'
        if idx > 0 and raw_lines[idx - 1].endswith(":") and (idx - 1) not in chosen_idxs:
            prev_cost = estimate_tokens(raw_lines[idx - 1])
            if used_tokens + prev_cost <= target_tokens:
                chosen_idxs.add(idx - 1)
                used_tokens += prev_cost
        if used_tokens >= int(target_tokens * 0.92):
            break

    ordered = [raw_lines[i] for i in sorted(chosen_idxs)]
    return "\n".join(ordered).strip()


def build_compressed_context(
    *,
    query: str,
    citations: list[dict[str, Any]],
    sql_result: dict[str, Any] | None,
    format_provenance_fn: Any,
    max_context_tokens: int = 1800,
    compress: bool = True,
    min_score_ratio: float = 0.58,
) -> CompressionResult:
    """Build score-filtered, sentence-compressed, token-budgeted evidence blocks."""
    raw_blocks: list[str] = []
    for cit in citations:
        if cit["source_type"] == "document":
            prov = format_provenance_fn(cit)
            body = str(cit.get("excerpt_full") or cit["excerpt"])
            raw_blocks.append(f"[{cit['citation_id']}] ({prov})\n{body}")
        else:
            rows = (sql_result or {}).get("rows") or []
            sql_text = (sql_result or {}).get("generated_sql") or ""
            raw_blocks.append(
                f"[{cit['citation_id']}] SQL: {sql_text}\nRows (up to 15): {rows[:15]}"
            )

    raw_tokens = estimate_tokens("\n\n".join(raw_blocks)) if raw_blocks else 0
    chunks_raw = len(citations)

    if not citations:
        return CompressionResult(
            context_blocks=[],
            raw_context_tokens=0,
            sent_context_tokens=0,
            tokens_saved=0,
            savings_pct=0.0,
            chunks_raw=0,
            chunks_kept=0,
            budget_limit=max_context_tokens,
        )

    if not compress:
        return CompressionResult(
            context_blocks=raw_blocks,
            raw_context_tokens=raw_tokens,
            sent_context_tokens=raw_tokens,
            tokens_saved=0,
            savings_pct=0.0,
            chunks_raw=chunks_raw,
            chunks_kept=chunks_raw,
            budget_limit=max_context_tokens,
        )

    # 1. Score-threshold tail pruning for document citations (always keep top 2 docs + SQL)
    doc_cits = [c for c in citations if c["source_type"] == "document"]
    sql_cits = [c for c in citations if c["source_type"] != "document"]
    top_doc_score = max((float(c.get("score") or 0.0) for c in doc_cits), default=0.0)

    kept_docs: list[dict[str, Any]] = []
    for idx, cit in enumerate(doc_cits):
        score = float(cit.get("score") or 0.0)
        is_agg = str(cit.get("section_heading") or "").startswith("Sheet Aggregation:")
        if idx < 2 or is_agg or top_doc_score <= 0.0 or score >= top_doc_score * min_score_ratio:
            kept_docs.append(cit)
    # Hard cap non-aggregation prose chunks sent to LLM at 4 highest-ranked hits
    def _is_agg(cit: dict[str, Any]) -> bool:
        return str(cit.get("section_heading") or "").startswith("Sheet Aggregation:")

    prose_docs = [c for c in kept_docs if not _is_agg(c)]
    if len(prose_docs) > 4:
        agg_docs = [c for c in kept_docs if _is_agg(c)]
        kept_docs = agg_docs + prose_docs[:4]

    # Keep original order across kept citations
    kept_ids = {c["citation_id"] for c in kept_docs} | {c["citation_id"] for c in sql_cits}
    ordered_kept = [c for c in citations if c["citation_id"] in kept_ids]

    # 2. Allocate tighter per-citation token budget under max_context_tokens
    per_item_cap = max(120, int(max_context_tokens / max(len(ordered_kept), 1)))
    sent_blocks: list[str] = []
    used = 0

    for rank_idx, cit in enumerate(ordered_kept):
        if cit["source_type"] == "document":
            prov = format_provenance_fn(cit)
            header = f"[{cit['citation_id']}] ({prov})\n"
            body = str(cit.get("excerpt_full") or cit["excerpt"])
            heading = str(cit.get("section_heading") or "")
            remaining = max(80, max_context_tokens - used - estimate_tokens(header))

            if _is_structured_block(body, heading):
                # Keep tabular / aggregation blocks intact up to remaining budget
                budget = min(remaining, max(per_item_cap * 2, 320))
                compressed_body = (
                    body.strip()
                    if estimate_tokens(body) <= budget
                    else _compress_passage(body, query, budget)
                )
            else:
                # Top-2 chunks get generous budget; secondary hits get tight extractive summaries
                target = min(per_item_cap, 220) if rank_idx < 2 else min(per_item_cap, 110)
                budget = min(remaining, max(target, 90))
                compressed_body = _compress_passage(body, query, budget)

            block = f"{header}{compressed_body}"
        else:
            rows = (sql_result or {}).get("rows") or []
            sql_text = (sql_result or {}).get("generated_sql") or ""
            # Cap SQL rows passed to LLM at 10 compact rows to save context tokens
            block = f"[{cit['citation_id']}] SQL: {sql_text}\nRows (up to 10): {rows[:10]}"

        block_toks = estimate_tokens(block)
        if sent_blocks and used + block_toks > max_context_tokens:
            continue
        sent_blocks.append(block)
        used += block_toks

    sent_tokens = estimate_tokens("\n\n".join(sent_blocks)) if sent_blocks else 0
    saved = max(0, raw_tokens - sent_tokens)
    savings_pct = round((saved / raw_tokens) * 100.0, 1) if raw_tokens > 0 else 0.0

    return CompressionResult(
        context_blocks=sent_blocks,
        raw_context_tokens=raw_tokens,
        sent_context_tokens=sent_tokens,
        tokens_saved=saved,
        savings_pct=savings_pct,
        chunks_raw=chunks_raw,
        chunks_kept=len(sent_blocks),
        budget_limit=max_context_tokens,
    )
