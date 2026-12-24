"""Configurable embedding providers (local_hash, sentence_transformers, Gemini, OpenAI)."""

import hashlib
import logging
import re
from functools import lru_cache
from typing import Protocol

import httpx
import numpy as np

from app.core.config import get_settings

logger = logging.getLogger(__name__)
_TOKEN_RE = re.compile(r"[a-z0-9_]+")


class EmbeddingProvider(Protocol):
    """Protocol implemented by all embedding providers."""

    dimension: int

    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        ...

    def embed_query(self, query: str) -> list[float]:
        ...


def _normalize_vector(vec: np.ndarray) -> list[float]:
    norm = float(np.linalg.norm(vec))
    if norm > 1e-12:
        vec = vec / norm
    return [round(float(x), 6) for x in vec.tolist()]


def _fit_dimension(values: list[float], target_dim: int) -> list[float]:
    arr = np.asarray(values, dtype=np.float32)
    if arr.shape[0] > target_dim:
        arr = arr[:target_dim]
    elif arr.shape[0] < target_dim:
        arr = np.pad(arr, (0, target_dim - arr.shape[0]))
    return _normalize_vector(arr)


class LocalHashEmbeddingProvider:
    """Zero-download deterministic 384-dim feature-hashing semantic/lexical embedding.

    Combines weighted word unigrams, bigrams, and character trigrams into a signed
    dense vector so both exact domain terms (e.g. `AC-RAG-200`) and morphological
    variants match cleanly without needing large local neural weights.
    """

    def __init__(self, dimension: int = 384) -> None:
        self.dimension = dimension

    def _hash_feature(self, feature: str, weight: float, accum: np.ndarray) -> None:
        digest = hashlib.blake2b(feature.encode("utf-8"), digest_size=8).digest()
        idx = int.from_bytes(digest[:4], "little") % self.dimension
        sign = 1.0 if (digest[4] & 1) == 0 else -1.0
        accum[idx] += sign * weight

    def _embed_single(self, text: str) -> list[float]:
        accum = np.zeros(self.dimension, dtype=np.float32)
        tokens = _TOKEN_RE.findall(text.lower())
        if not tokens:
            return accum.tolist()

        for tok in tokens:
            self._hash_feature(f"w:{tok}", 1.6, accum)
            padded = f"<{tok}>"
            if len(padded) >= 3:
                for i in range(len(padded) - 2):
                    self._hash_feature(f"c:{padded[i:i+3]}", 0.45, accum)

        for i in range(len(tokens) - 1):
            self._hash_feature(f"b:{tokens[i]}_{tokens[i+1]}", 1.15, accum)

        return _normalize_vector(accum)

    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        return [self._embed_single(t) for t in texts]

    def embed_query(self, query: str) -> list[float]:
        return self._embed_single(query)


class SentenceTransformerEmbeddingProvider:
    """Optional local HuggingFace embedding provider (fits comfortably in 6 GB VRAM)."""

    def __init__(self, model_name: str, device: str, dimension: int) -> None:
        try:
            from sentence_transformers import SentenceTransformer
        except ImportError as exc:
            raise RuntimeError(
                "sentence-transformers is not installed. Install optional `[gpu]` extra "
                "or set EMBEDDING_PROVIDER=local_hash."
            ) from exc

        resolved_device = None if device == "auto" else device
        self.model = SentenceTransformer(model_name, device=resolved_device)
        self.dimension = dimension

    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        vecs = self.model.encode(texts, normalize_embeddings=True)
        return [_fit_dimension(row.tolist(), self.dimension) for row in vecs]

    def embed_query(self, query: str) -> list[float]:
        vecs = self.embed_texts([query])
        return vecs[0] if vecs else [0.0] * self.dimension


class GeminiEmbeddingProvider:
    """Google Gemini text-embedding REST provider."""

    def __init__(
        self, api_key: str, model: str = "text-embedding-004", dimension: int = 384
    ) -> None:
        self.api_key = api_key
        self.model = model
        self.dimension = dimension

    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        results: list[list[float]] = []
        endpoint = (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{self.model}:embedContent"
        )
        headers = {"x-goog-api-key": self.api_key}
        with httpx.Client(timeout=20.0) as client:
            for item in texts:
                resp = client.post(
                    endpoint,
                    headers=headers,
                    json={
                        "model": f"models/{self.model}",
                        "content": {"parts": [{"text": item[:8000]}]},
                        "outputDimensionality": self.dimension,
                    },
                )
                resp.raise_for_status()
                values = resp.json()["embedding"]["values"]
                results.append(_fit_dimension(values, self.dimension))
        return results

    def embed_query(self, query: str) -> list[float]:
        return self.embed_texts([query])[0]


class OpenAICompatEmbeddingProvider:
    """OpenAI-compatible /embeddings REST provider."""

    def __init__(
        self, api_key: str, base_url: str, model: str, dimension: int = 384
    ) -> None:
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.dimension = dimension

    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        headers = {"Authorization": f"Bearer {self.api_key}"}
        payload = {"model": self.model, "input": [t[:8000] for t in texts]}
        with httpx.Client(timeout=25.0) as client:
            resp = client.post(f"{self.base_url}/embeddings", headers=headers, json=payload)
            resp.raise_for_status()
            data = resp.json()["data"]
        return [_fit_dimension(item["embedding"], self.dimension) for item in data]

    def embed_query(self, query: str) -> list[float]:
        return self.embed_texts([query])[0]


@lru_cache(maxsize=4)
def _cached_provider(
    provider_name: str,
    model_name: str,
    device: str,
    dimension: int,
    gemini_key: str,
    openai_key: str,
    openai_base_url: str,
) -> EmbeddingProvider:
    if provider_name == "sentence_transformers":
        return SentenceTransformerEmbeddingProvider(model_name, device, dimension)
    if provider_name == "gemini":
        if not gemini_key:
            logger.warning("GEMINI_API_KEY not set; falling back to local_hash embeddings.")
            return LocalHashEmbeddingProvider(dimension=dimension)
        return GeminiEmbeddingProvider(api_key=gemini_key, dimension=dimension)
    if provider_name == "openai_compatible":
        if not openai_key:
            logger.warning("OPENAI_COMPAT_API_KEY not set; falling back to local_hash embeddings.")
            return LocalHashEmbeddingProvider(dimension=dimension)
        return OpenAICompatEmbeddingProvider(
            api_key=openai_key,
            base_url=openai_base_url,
            model=model_name,
            dimension=dimension,
        )
    return LocalHashEmbeddingProvider(dimension=dimension)


def get_embedding_provider() -> EmbeddingProvider:
    """Instantiate or return cached embedding provider based on active configuration."""
    settings = get_settings()
    return _cached_provider(
        settings.embedding_provider,
        settings.embedding_model,
        settings.embedding_device,
        settings.embedding_dimension,
        settings.gemini_api_key or "",
        settings.openai_compat_api_key or "",
        settings.openai_compat_base_url,
    )
