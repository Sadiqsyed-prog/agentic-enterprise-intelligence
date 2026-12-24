"""Configurable reranking providers (none, lexical_cross, cross_encoder)."""

import logging
import re
from functools import lru_cache
from typing import Protocol

from app.core.config import get_settings

logger = logging.getLogger(__name__)
_TERM_RE = re.compile(r"[a-z0-9_]+")
_STOPWORDS = {
    "the",
    "and",
    "for",
    "are",
    "was",
    "were",
    "what",
    "which",
    "who",
    "when",
    "where",
    "how",
    "with",
    "from",
    "that",
    "this",
    "into",
    "about",
    "does",
    "did",
    "have",
    "has",
    "can",
    "our",
    "all",
}


def content_terms(text: str) -> list[str]:
    return [t for t in _TERM_RE.findall(text.lower()) if len(t) >= 2 and t not in _STOPWORDS]


class Reranker(Protocol):
    def score_pairs(self, query: str, texts: list[str]) -> list[float]:
        ...


class NoOpReranker:
    def score_pairs(self, query: str, texts: list[str]) -> list[float]:
        return [0.0 for _ in texts]


class LexicalCrossReranker:
    """Lightweight deterministic query-passage alignment scorer (zero model weights)."""

    def score_pairs(self, query: str, texts: list[str]) -> list[float]:
        q_terms = content_terms(query)
        if not q_terms:
            return [0.0 for _ in texts]
        q_set = set(q_terms)
        q_bigrams = {f"{q_terms[i]} {q_terms[i+1]}" for i in range(len(q_terms) - 1)}

        scores: list[float] = []
        for passage in texts:
            p_lower = passage.lower()
            p_terms = set(content_terms(passage))
            term_cov = len(q_set & p_terms) / max(len(q_set), 1)
            bigram_cov = 0.0
            if q_bigrams:
                hits = sum(1 for bg in q_bigrams if bg in p_lower)
                bigram_cov = hits / len(q_bigrams)
            score = round(0.75 * term_cov + 0.25 * bigram_cov, 4)
            scores.append(score)
        return scores


class CrossEncoderReranker:
    """Optional HuggingFace CrossEncoder reranker (requires `[gpu]` extra)."""

    def __init__(self, model_name: str, device: str) -> None:
        try:
            from sentence_transformers import CrossEncoder
        except ImportError as exc:
            raise RuntimeError(
                "sentence-transformers is required for cross_encoder reranker."
            ) from exc
        resolved_device = None if device == "auto" else device
        self.model = CrossEncoder(model_name, device=resolved_device)

    def score_pairs(self, query: str, texts: list[str]) -> list[float]:
        if not texts:
            return []
        raw = self.model.predict([(query, text) for text in texts])
        return [round(float(x), 4) for x in raw]


@lru_cache(maxsize=2)
def _get_reranker_cached(provider: str, model_name: str, device: str) -> Reranker:
    if provider == "none":
        return NoOpReranker()
    if provider == "cross_encoder":
        try:
            return CrossEncoderReranker(model_name=model_name, device=device)
        except Exception as exc:
            logger.warning("CrossEncoder unavailable (%s); falling back to lexical_cross.", exc)
            return LexicalCrossReranker()
    return LexicalCrossReranker()


def get_reranker() -> Reranker:
    settings = get_settings()
    return _get_reranker_cached(
        settings.reranker_provider,
        settings.reranker_model,
        settings.embedding_device,
    )
