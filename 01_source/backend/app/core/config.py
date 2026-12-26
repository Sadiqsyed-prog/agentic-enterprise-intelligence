"""Typed Pydantic application settings with safe path resolution."""

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# Resolve canonical repository directories regardless of current working directory.
BACKEND_DIR = Path(__file__).resolve().parents[2]
SOURCE_DIR = BACKEND_DIR.parent
REPO_ROOT = SOURCE_DIR.parent
SAMPLE_DATA_DIR = REPO_ROOT / "_reference" / "sample_data"
ENV_FILE_PATH = REPO_ROOT / ".env"


def _resolve_backend_relative(raw_path: str) -> Path:
    path = Path(raw_path)
    if path.is_absolute():
        return path
    return (BACKEND_DIR / path).resolve()


def resolve_sqlite_url_path(db_url: str) -> str:
    """Normalize relative SQLite URLs so they resolve predictably under BACKEND_DIR."""
    prefix = "sqlite:///"
    if not db_url.startswith(prefix):
        return db_url
    raw_path = db_url[len(prefix) :]
    if raw_path == ":memory:" or raw_path.startswith("file:"):
        return db_url
    path_obj = Path(raw_path)
    if not path_obj.is_absolute():
        path_obj = (BACKEND_DIR / path_obj).resolve()
    path_obj.parent.mkdir(parents=True, exist_ok=True)
    return f"sqlite:///{path_obj.as_posix()}"


class Settings(BaseSettings):
    """Application settings loaded from environment variables and root `.env`."""

    model_config = SettingsConfigDict(
        env_file=str(ENV_FILE_PATH) if ENV_FILE_PATH.exists() else None,
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # Application
    app_name: str = "Agentic Enterprise Intelligence System"
    app_env: Literal["development", "test", "production"] = "development"
    debug: bool = True
    api_v1_prefix: str = "/api/v1"
    log_level: str = "INFO"
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    # Security & Auth
    jwt_secret_key: str = Field(
        default="dev-only-insecure-change-me-32-character-secret-key",
        min_length=16,
    )
    jwt_algorithm: str = "HS256"
    jwt_access_token_expire_minutes: int = 120
    auth_rate_limit_per_minute: int = 20
    query_rate_limit_per_minute: int = 30

    # Demo Seeding (clearly labeled synthetic demo accounts)
    seed_demo_data: bool = True
    demo_admin_email: str = "admin@aei-demo.org"
    demo_admin_password: str = "AdminDemo!2026"
    demo_analyst_email: str = "analyst@aei-demo.org"
    demo_analyst_password: str = "AnalystDemo!2026"
    demo_viewer_email: str = "viewer@aei-demo.org"
    demo_viewer_password: str = "ViewerDemo!2026"

    # Databases
    database_url: str = "sqlite:///./data/aei_app.db"
    analytics_database_url: str = "sqlite:///./data/aei_analytics.db"
    analytics_max_rows: int = Field(default=100, ge=1, le=500)
    analytics_statement_timeout_ms: int = Field(default=3000, ge=250, le=30000)

    # Storage & Ingestion
    upload_storage_dir: str = "./storage/uploads"
    max_upload_size_mb: int = Field(default=15, ge=1, le=100)
    allowed_upload_extensions: str = (
        ".pdf,.docx,.txt,.md,.csv,.xlsx,.eml,.png,.jpg,.jpeg,.webp"
    )
    chunk_size_chars: int = Field(default=750, ge=200, le=4000)
    chunk_overlap_chars: int = Field(default=120, ge=0, le=1000)
    max_image_pixels: int = Field(default=25_000_000, ge=100_000, le=100_000_000)

    # Privacy-first Opt-In Visual/OCR Extraction (uses single GEMINI_API_KEY when enabled)
    vision_provider: Literal["disabled", "gemini"] = "disabled"
    vision_model: str | None = None
    allow_external_vision_egress: bool = False
    vision_max_pages_per_doc: int = Field(default=10, ge=1, le=50)

    # LLM Provider Abstraction
    llm_provider: Literal[
        "deterministic_offline", "gemini", "openai_compatible", "local_ollama"
    ] = "deterministic_offline"
    llm_model: str = "gemini-3.5-flash-lite"
    llm_temperature: float = Field(default=0.1, ge=0.0, le=1.0)
    llm_max_tokens: int = Field(default=900, ge=128, le=4096)
    llm_timeout_seconds: int = Field(default=30, ge=5, le=120)

    gemini_api_key: str | None = None
    openai_compat_api_key: str | None = None
    openai_compat_base_url: str = "https://api.openai.com/v1"
    openai_compat_model: str = "gpt-4o-mini"

    # Local LLM Runtime (Ollama / LM Studio / llama.cpp OpenAI-compatible)
    local_llm_base_url: str = "http://127.0.0.1:11434/v1"
    local_llm_model: str = "qwen3.5:4b"

    # Embedding & Hybrid Retrieval
    embedding_provider: Literal[
        "local_hash", "sentence_transformers", "gemini", "openai_compatible"
    ] = "local_hash"
    embedding_model: str = "BAAI/bge-small-en-v1.5"
    embedding_dimension: int = 384
    embedding_device: Literal["auto", "cpu", "cuda"] = "auto"

    reranker_provider: Literal["none", "lexical_cross", "cross_encoder"] = "lexical_cross"
    reranker_model: str = "cross-encoder/ms-marco-MiniLM-L-6-v2"
    hybrid_vector_weight: float = Field(default=0.55, ge=0.0, le=1.0)
    hybrid_bm25_weight: float = Field(default=0.45, ge=0.0, le=1.0)
    hybrid_rrf_k: int = Field(default=60, ge=1, le=200)
    retrieval_top_k: int = Field(default=6, ge=1, le=20)
    rag_max_context_tokens: int = Field(default=1800, ge=256, le=32000)
    rag_compress_context: bool = True
    rag_min_score_ratio: float = Field(default=0.58, ge=0.0, le=0.95)

    # Optional Evaluation Frameworks
    eval_use_ragas: bool = False
    eval_use_deepeval: bool = False

    # Optional single-container static SPA serving (e.g. Railway / single-service deploys)
    serve_frontend_dir: str | None = None

    @field_validator("chunk_overlap_chars")
    @classmethod
    def validate_overlap(cls, overlap: int, info) -> int:
        chunk_size = info.data.get("chunk_size_chars", 750)
        if overlap >= chunk_size:
            raise ValueError("chunk_overlap_chars must be strictly smaller than chunk_size_chars")
        return overlap

    @property
    def cors_origin_list(self) -> list[str]:
        return [item.strip() for item in self.cors_origins.split(",") if item.strip()]

    @property
    def allowed_extensions_set(self) -> set[str]:
        return {
            item.strip().lower()
            for item in self.allowed_upload_extensions.split(",")
            if item.strip()
        }

    @property
    def max_upload_bytes(self) -> int:
        return self.max_upload_size_mb * 1024 * 1024

    @property
    def resolved_upload_dir(self) -> Path:
        path = _resolve_backend_relative(self.upload_storage_dir)
        path.mkdir(parents=True, exist_ok=True)
        return path

    @property
    def resolved_database_url(self) -> str:
        return resolve_sqlite_url_path(self.database_url)

    @property
    def resolved_analytics_database_url(self) -> str:
        return resolve_sqlite_url_path(self.analytics_database_url)


_RUNTIME_LLM_OVERRIDE: dict[str, str] = {}


def is_local_base_url(url: str) -> bool:
    """Return True when an OpenAI-compatible URL points cleanly to loopback/local host."""
    lower = url.strip().lower()
    return any(
        lower.startswith(prefix)
        for prefix in (
            "http://127.0.0.1",
            "http://localhost",
            "http://[::1]",
            "https://127.0.0.1",
            "https://localhost",
        )
    )


def set_runtime_llm_override(provider: str, model: str | None = None) -> None:
    """Set in-memory runtime LLM provider override among configured safe server presets."""
    _RUNTIME_LLM_OVERRIDE.clear()
    _RUNTIME_LLM_OVERRIDE["provider"] = provider
    if model:
        _RUNTIME_LLM_OVERRIDE["model"] = model.strip()


def clear_runtime_llm_override() -> None:
    """Clear active runtime LLM override back to .env defaults."""
    _RUNTIME_LLM_OVERRIDE.clear()


def get_effective_llm_config() -> tuple[str, str]:
    """Resolve active (provider, model_name) honoring safe in-memory Admin override."""
    settings = get_settings()
    provider = _RUNTIME_LLM_OVERRIDE.get("provider") or settings.llm_provider
    override_model = _RUNTIME_LLM_OVERRIDE.get("model")
    if override_model:
        return provider, override_model
    if provider == "local_ollama":
        return provider, settings.local_llm_model
    if provider == "openai_compatible":
        return provider, settings.openai_compat_model
    if provider == "deterministic_offline":
        return provider, "deterministic-rule-synth-v1"
    return provider, settings.llm_model


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached settings singleton."""
    return Settings()
