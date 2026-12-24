"""Pytest fixtures providing isolated per-test SQLite databases and TestClient."""

import sys
from collections.abc import Generator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

BACKEND_DIR = Path(__file__).resolve().parents[2] / "01_source" / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.core.config import clear_runtime_llm_override, get_settings  # noqa: E402
from app.core.rate_limit import rate_limiter  # noqa: E402
from app.db.session import clear_engine_caches  # noqa: E402
from app.main import create_app  # noqa: E402


@pytest.fixture()
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Generator[TestClient, None, None]:
    """Create an isolated FastAPI TestClient backed by temporary SQLite files and storage."""
    app_db = tmp_path / "test_app.db"
    analytics_db = tmp_path / "test_analytics.db"
    upload_dir = tmp_path / "uploads"

    monkeypatch.setenv("APP_ENV", "test")
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{app_db.as_posix()}")
    monkeypatch.setenv("ANALYTICS_DATABASE_URL", f"sqlite:///{analytics_db.as_posix()}")
    monkeypatch.setenv("UPLOAD_STORAGE_DIR", str(upload_dir))
    monkeypatch.setenv("SEED_DEMO_DATA", "true")
    monkeypatch.setenv("LLM_PROVIDER", "deterministic_offline")
    monkeypatch.setenv("EMBEDDING_PROVIDER", "local_hash")
    monkeypatch.setenv("RERANKER_PROVIDER", "lexical_cross")
    monkeypatch.setenv("JWT_SECRET_KEY", "test-only-super-secret-key-at-least-32-chars")

    clear_runtime_llm_override()
    get_settings.cache_clear()
    clear_engine_caches()
    rate_limiter.reset()

    app = create_app()
    with TestClient(app) as test_client:
        yield test_client

    clear_runtime_llm_override()
    get_settings.cache_clear()
    clear_engine_caches()
    rate_limiter.reset()


def login_token(client: TestClient, email: str, password: str) -> str:
    """Helper to authenticate and return a bearer JWT token."""
    resp = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert resp.status_code == 200, resp.text
    return str(resp.json()["access_token"])


def auth_headers(token: str) -> dict[str, str]:
    """Build Authorization header dict."""
    return {"Authorization": f"Bearer {token}"}
