"""Configurable LLM synthesis abstraction with Cloud, Local Ollama, and offline support."""

import logging
import re
from dataclasses import dataclass
from typing import Any

import httpx

from app.core.config import get_effective_llm_config, get_settings, is_local_base_url
from app.retrieval.reranker import content_terms
from app.retrieval.tokens import build_compressed_context, estimate_tokens, tokenizer_mode

logger = logging.getLogger(__name__)
_SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?])\s+|\n+")
_EMBEDDED_TAG_RE = re.compile(r"\[(C\d+|SQL\d+)\]")


@dataclass
class SynthesisResult:
    text: str
    provider: str
    model: str
    used_fallback: bool = False
    token_usage: dict[str, Any] | None = None


def call_configured_llm(
    prompt: str,
    *,
    system_prompt: str | None = None,
    temperature: float | None = None,
    max_tokens: int | None = None,
) -> tuple[str, str, str, dict[str, int] | None] | None:
    """Invoke active Cloud or Local LLM; return (text, provider, model, api_usage) or None."""
    settings = get_settings()
    provider, model_name = get_effective_llm_config()
    if provider == "deterministic_offline":
        return None

    temp = settings.llm_temperature if temperature is None else temperature
    limit = settings.llm_max_tokens if max_tokens is None else max_tokens

    try:
        if provider == "gemini" and settings.gemini_api_key:
            url = (
                "https://generativelanguage.googleapis.com/v1beta/models/"
                f"{model_name}:generateContent"
            )
            full_prompt = f"{system_prompt}\n\n{prompt}" if system_prompt else prompt
            payload: dict[str, Any] = {
                "contents": [{"parts": [{"text": full_prompt}]}],
                "generationConfig": {"temperature": temp, "maxOutputTokens": limit},
            }
            with httpx.Client(timeout=settings.llm_timeout_seconds) as client:
                resp = client.post(
                    url,
                    headers={"x-goog-api-key": settings.gemini_api_key},
                    json=payload,
                )
                resp.raise_for_status()
                body = resp.json()
                parts = body["candidates"][0]["content"]["parts"]
                text = "".join(p.get("text", "") for p in parts if not p.get("thought"))
                meta = body.get("usageMetadata") or {}
                api_usage = None
                if "promptTokenCount" in meta or "totalTokenCount" in meta:
                    p_tok = int(meta.get("promptTokenCount") or 0)
                    c_tok = int(meta.get("candidatesTokenCount") or 0)
                    t_tok = int(meta.get("totalTokenCount") or (p_tok + c_tok))
                    api_usage = {
                        "prompt_tokens": p_tok,
                        "completion_tokens": c_tok,
                        "total_tokens": t_tok,
                    }
            return text.strip(), "gemini", model_name, api_usage

        if provider in {"local_ollama", "openai_compatible"}:
            base_url = (
                settings.local_llm_base_url
                if provider == "local_ollama"
                else settings.openai_compat_base_url
            )
            api_key = settings.openai_compat_api_key or ""
            is_local = provider == "local_ollama" or is_local_base_url(base_url)
            if not is_local and not api_key:
                return None

            messages: list[dict[str, str]] = []
            if system_prompt:
                messages.append({"role": "system", "content": system_prompt})
            messages.append({"role": "user", "content": prompt})

            oa_payload: dict[str, Any] = {
                "model": model_name,
                "temperature": temp,
                "max_tokens": limit,
                "messages": messages,
            }
            url = f"{base_url.rstrip('/')}/chat/completions"
            headers = {"Authorization": f"Bearer {api_key or 'local'}"}
            with httpx.Client(timeout=settings.llm_timeout_seconds) as client:
                resp = client.post(url, headers=headers, json=oa_payload)
                resp.raise_for_status()
                body = resp.json()
                text = body["choices"][0]["message"]["content"]
                usage = body.get("usage") or {}
                api_usage = None
                if "prompt_tokens" in usage or "total_tokens" in usage:
                    p_tok = int(usage.get("prompt_tokens") or 0)
                    c_tok = int(usage.get("completion_tokens") or 0)
                    t_tok = int(usage.get("total_tokens") or (p_tok + c_tok))
                    api_usage = {
                        "prompt_tokens": p_tok,
                        "completion_tokens": c_tok,
                        "total_tokens": t_tok,
                    }
            return text.strip(), provider, model_name, api_usage
    except Exception as exc:
        logger.warning("LLM invocation failed for provider=%s: %s", provider, exc)
    return None


def probe_local_ollama() -> dict[str, Any]:
    """Safely inspect whether a local Ollama endpoint is reachable and which models exist."""
    settings = get_settings()
    base = settings.local_llm_base_url.rstrip("/")
    ollama_root = base[:-3] if base.endswith("/v1") else base
    if not is_local_base_url(ollama_root):
        return {
            "base_url": base,
            "configured_model": settings.local_llm_model,
            "reachable": False,
            "installed_models": [],
            "recommended_6gb_model": "qwen3.5:4b",
        }

    installed: list[str] = []
    reachable = False
    try:
        with httpx.Client(timeout=1.2) as client:
            resp = client.get(f"{ollama_root}/api/tags")
            if resp.status_code == 200:
                reachable = True
                models_json = resp.json().get("models") or []
                installed = [str(m.get("name")) for m in models_json if m.get("name")]
    except Exception:
        reachable = False

    return {
        "base_url": base,
        "configured_model": settings.local_llm_model,
        "reachable": reachable,
        "installed_models": installed[:20],
        "recommended_6gb_model": "qwen3.5:4b",
    }


def _format_chunk_provenance(chunk: dict[str, Any]) -> str:
    parts = [str(chunk.get("document_name", "document"))]
    if chunk.get("page_number"):
        parts.append(f"p.{chunk['page_number']}")
    if chunk.get("section_heading"):
        parts.append(str(chunk["section_heading"]))
    if chunk.get("sheet_name"):
        parts.append(f"sheet={chunk['sheet_name']}")
    if chunk.get("row_range"):
        parts.append(str(chunk["row_range"]))
    return " | ".join(parts)


def _select_best_sentences(text: str, query: str, max_sentences: int = 4) -> str:
    q_terms = set(content_terms(query))
    normalized = re.sub(r":\s*\n+", ": ", text)
    raw_parts = [s.strip() for s in _SENTENCE_SPLIT_RE.split(normalized) if s.strip()]
    if not raw_parts:
        return text[:320].strip()

    scored: list[tuple[int, int, str]] = []
    for idx, sent in enumerate(raw_parts):
        s_terms = set(content_terms(sent))
        overlap = len(q_terms & s_terms)
        scored.append((overlap, -idx, sent))
    scored.sort(reverse=True)
    chosen = [item[2] for item in scored[:max_sentences]]
    joined = _EMBEDDED_TAG_RE.sub(r"`\1`", " ".join(chosen))
    return joined[:480] + ("..." if len(joined) > 480 else "")


def _build_deterministic_synthesis(
    *,
    query: str,
    route_mode: str,
    citations: list[dict[str, Any]],
    sql_result: dict[str, Any] | None,
) -> str:
    doc_citations = [c for c in citations if c["source_type"] == "document"]
    sql_citations = [c for c in citations if c["source_type"] == "sql_analytics"]

    if not doc_citations and not sql_citations:
        return (
            "### Retrieved Evidence\n"
            "No supporting passages were found in the indexed documents or allowlisted analytics "
            "tables for this query.\n\n"
            "### Analytical Inference\n"
            "None — refusing to speculate without retrieved evidence.\n\n"
            "### Evidence Gaps / Limitations\n"
            "Insufficient evidence in the current knowledge base. Upload relevant PDF/DOCX/CSV/"
            "XLSX files or query connected allowlisted database tables."
        )

    evidence_lines: list[str] = []
    for cit in doc_citations[:5]:
        cid = cit["citation_id"]
        prov = _format_chunk_provenance(cit)
        raw_excerpt = str(cit.get("excerpt_full") or cit["excerpt"])
        heading = str(cit.get("section_heading") or "")
        if heading.startswith("Sheet Aggregation:"):
            snippet = " ".join(raw_excerpt.split())[:700]
        else:
            snippet = _select_best_sentences(raw_excerpt, query)
        evidence_lines.append(f"- **[{cid}]** ({prov}): {snippet}")

    if sql_result and sql_result.get("status") == "executed" and sql_citations:
        sql_cit = sql_citations[0]
        rows = sql_result.get("rows") or []
        cols = sql_result.get("columns") or []
        row_count = int(sql_result.get("row_count") or 0)
        tables = ", ".join(sql_result.get("referenced_tables") or [])
        preview_items = []
        for row in rows[:5]:
            formatted_cells = ", ".join(f"{k}={row.get(k)}" for k in cols[:5])
            preview_items.append(f"({formatted_cells})")
        summary_str = "; ".join(preview_items) if preview_items else "0 rows returned"
        evidence_lines.append(
            f"- **[{sql_cit['citation_id']}]** (Read-only SQL on `{tables}`, "
            f"{row_count} row(s)): {summary_str}"
        )

    inference_points: list[str] = []
    if doc_citations and sql_citations:
        doc_tags = ", ".join(f"[{c['citation_id']}]" for c in doc_citations[:3])
        inference_points.append(
            f"Combining document/spreadsheet evidence ({doc_tags}) "
            f"with structured query results ([{sql_citations[0]['citation_id']}]) confirms aligned "
            "cross-source findings across uploaded files and structured metrics."
        )
    elif doc_citations:
        top_names = list(dict.fromkeys(str(c["document_name"]) for c in doc_citations[:3]))
        inference_points.append(
            f"Direct verified evidence spans {len(doc_citations)} source item(s) across "
            f"{', '.join(top_names)}."
        )
    elif sql_citations and sql_result:
        rows = sql_result.get("rows") or []
        if rows:
            first = rows[0]
            cols = sql_result.get("columns") or []
            lead_desc = ", ".join(f"{k}={first.get(k)}" for k in cols[:3])
            inference_points.append(
                f"Based on the bounded read-only SQL result [{sql_citations[0]['citation_id']}], "
                f"the leading record is {lead_desc}."
            )

    gaps = (
        "Findings reflect only the currently uploaded documents/spreadsheets and connected "
        f"analytics tables (route={route_mode})."
    )
    if sql_result and sql_result.get("status") == "executed" and not sql_result.get("rows"):
        gaps = (
            "The connected SQL database matched zero rows for part of this query; "
            "uploaded documents and spreadsheets were checked where available."
        )

    return (
        "### Retrieved Evidence\n"
        + "\n".join(evidence_lines)
        + "\n\n### Analytical Inference\n"
        + " ".join(inference_points)
        + "\n\n### Evidence Gaps / Limitations\n"
        + gaps
    )


def _build_llm_prompt(
    *,
    query: str,
    evidence_blocks: list[str],
) -> str:
    evidence_text = "\n\n".join(evidence_blocks) if evidence_blocks else "(NO EVIDENCE RETRIEVED)"
    return (
        "You are an enterprise intelligence assistant. Follow these rules strictly:\n"
        "1. Use ONLY the numbered evidence blocks below. "
        "Never invent facts, numbers, or citations.\n"
        "2. Cite facts inline using exact tokens like [C1], [C2], or [SQL1].\n"
        "3. Format your answer into three markdown sections:\n"
        "   ### Retrieved Evidence\n"
        "   ### Analytical Inference\n"
        "   ### Evidence Gaps / Limitations\n"
        "4. Distinguish exact spreadsheet/SQL observations from analytical conclusions, "
        "and state clearly if any requested dimension is missing.\n\n"
        f"USER QUESTION:\n{query}\n\n"
        f"VERIFIED CONTEXT:\n{evidence_text}"
    )


def synthesize_grounded_answer(
    *,
    query: str,
    route_mode: str,
    citations: list[dict[str, Any]],
    sql_result: dict[str, Any] | None,
) -> SynthesisResult:
    """Synthesize a citation-anchored answer with token budgeting & usage telemetry."""
    settings = get_settings()
    provider, _ = get_effective_llm_config()
    comp = build_compressed_context(
        query=query,
        citations=citations,
        sql_result=sql_result,
        format_provenance_fn=_format_chunk_provenance,
        max_context_tokens=settings.rag_max_context_tokens,
        compress=settings.rag_compress_context,
        min_score_ratio=settings.rag_min_score_ratio,
    )
    prompt = _build_llm_prompt(query=query, evidence_blocks=comp.context_blocks)
    est_prompt_tokens = estimate_tokens(prompt)
    base_tokenizer = tokenizer_mode()

    def _assemble_usage(
        answer_text: str, api_usage: dict[str, int] | None, source: str
    ) -> dict[str, Any]:
        if api_usage is not None:
            p_tok = api_usage["prompt_tokens"]
            c_tok = api_usage["completion_tokens"]
            t_tok = api_usage["total_tokens"]
            used_tok = "provider_api"
        else:
            p_tok = est_prompt_tokens
            c_tok = estimate_tokens(answer_text)
            t_tok = p_tok + c_tok
            used_tok = base_tokenizer
        sys_q_tok = max(0, p_tok - comp.sent_context_tokens)
        return {
            "prompt_tokens": p_tok,
            "system_query_tokens": sys_q_tok,
            "context_tokens_raw": comp.raw_context_tokens,
            "context_tokens_sent": comp.sent_context_tokens,
            "completion_tokens": c_tok,
            "total_tokens": t_tok,
            "tokens_saved": comp.tokens_saved,
            "savings_pct": comp.savings_pct,
            "budget_limit": comp.budget_limit,
            "chunks_raw": comp.chunks_raw,
            "chunks_kept": comp.chunks_kept,
            "source": source,
            "tokenizer": used_tok,
        }

    if not citations or provider == "deterministic_offline":
        text = _build_deterministic_synthesis(
            query=query,
            route_mode=route_mode,
            citations=citations,
            sql_result=sql_result,
        )
        return SynthesisResult(
            text=text,
            provider="deterministic_offline",
            model="deterministic-rule-synth-v1",
            used_fallback=False,
            token_usage=_assemble_usage(text, None, "estimated_offline"),
        )

    llm_res = call_configured_llm(prompt)
    if llm_res is not None:
        text, used_provider, used_model, api_usage = llm_res
        src = "provider_exact" if api_usage is not None else "estimated_provider"
        return SynthesisResult(
            text=text,
            provider=used_provider,
            model=used_model,
            token_usage=_assemble_usage(text, api_usage, src),
        )

    text = _build_deterministic_synthesis(
        query=query,
        route_mode=route_mode,
        citations=citations,
        sql_result=sql_result,
    )
    return SynthesisResult(
        text=text,
        provider="deterministic_offline",
        model="deterministic-rule-synth-v1",
        used_fallback=True,
        token_usage=_assemble_usage(text, None, "estimated_offline"),
    )
