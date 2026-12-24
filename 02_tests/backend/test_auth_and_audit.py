"""Phase 2 tests: health, Alembic migration, JWT auth, RBAC, and audit logging."""

import os
import subprocess
import sys
from pathlib import Path

from conftest import auth_headers, login_token
from fastapi.testclient import TestClient

REPO_ROOT = Path(__file__).resolve().parents[2]
MIGRATIONS_DIR = REPO_ROOT / "01_source" / "migrations"


def test_health_endpoint_no_secrets_exposed(client: TestClient) -> None:
    resp = client.get("/api/v1/health")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "ok"
    assert data["database_connected"] is True
    assert data["analytics_db_connected"] is True
    assert "jwt_secret_key" not in data
    assert "gemini_api_key" not in data


def test_alembic_upgrade_head_clean_sqlite(tmp_path: Path) -> None:
    db_file = tmp_path / "alembic_verify.db"
    full_env = os.environ.copy()
    full_env["DATABASE_URL"] = f"sqlite:///{db_file.as_posix()}"
    full_env["ANALYTICS_DATABASE_URL"] = f"sqlite:///{(tmp_path / 'an.db').as_posix()}"
    result = subprocess.run(  # noqa: S603
        [
            sys.executable,
            "-m",
            "alembic",
            "-c",
            str(MIGRATIONS_DIR / "alembic.ini"),
            "upgrade",
            "head",
        ],
        cwd=str(MIGRATIONS_DIR),
        env=full_env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, f"STDOUT:\n{result.stdout}\nSTDERR:\n{result.stderr}"
    assert db_file.exists()


def test_register_defaults_to_viewer_and_login_works(client: TestClient) -> None:
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "email": "new.student@aei-demo.org",
            "full_name": "CS20 Student",
            "password": "StrongPassword!123",
        },
    )
    assert reg.status_code == 201, reg.text
    created = reg.json()
    assert created["role"] == "viewer"
    assert "password" not in created
    assert "password_hash" not in created

    token = login_token(client, "new.student@aei-demo.org", "StrongPassword!123")
    me = client.get("/api/v1/auth/me", headers=auth_headers(token))
    assert me.status_code == 200
    assert me.json()["email"] == "new.student@aei-demo.org"


def test_invalid_login_rejected_and_audit_logged(client: TestClient) -> None:
    bad = client.post(
        "/api/v1/auth/login",
        json={"email": "analyst@aei-demo.org", "password": "WrongPassword!"},
    )
    assert bad.status_code == 401

    admin_token = login_token(client, "admin@aei-demo.org", "AdminDemo!2026")
    logs = client.get(
        "/api/v1/admin/audit-logs?action=auth.login_failed",
        headers=auth_headers(admin_token),
    )
    assert logs.status_code == 200
    items = logs.json()
    assert len(items) >= 1
    assert items[0]["status"] == "denied"
    assert items[0]["user_email"] == "analyst@aei-demo.org"


def test_rbac_enforcement_and_admin_role_management(client: TestClient) -> None:
    viewer_token = login_token(client, "viewer@aei-demo.org", "ViewerDemo!2026")
    analyst_token = login_token(client, "analyst@aei-demo.org", "AnalystDemo!2026")
    admin_token = login_token(client, "admin@aei-demo.org", "AdminDemo!2026")

    # Viewer and analyst cannot read admin audit logs or users
    resp_v = client.get("/api/v1/admin/audit-logs", headers=auth_headers(viewer_token))
    assert resp_v.status_code == 403
    resp_a = client.get("/api/v1/admin/users", headers=auth_headers(analyst_token))
    assert resp_a.status_code == 403
    assert client.get("/api/v1/admin/users").status_code == 401

    # Admin can inspect users and promote viewer -> analyst
    users_resp = client.get("/api/v1/admin/users", headers=auth_headers(admin_token))
    assert users_resp.status_code == 200
    users = users_resp.json()
    viewer_row = next(u for u in users if u["email"] == "viewer@aei-demo.org")

    patch_resp = client.patch(
        f"/api/v1/admin/users/{viewer_row['id']}/role",
        json={"role": "analyst"},
        headers=auth_headers(admin_token),
    )
    assert patch_resp.status_code == 200
    assert patch_resp.json()["role"] == "analyst"

    # Admin cannot self-demote
    admin_row = next(u for u in users if u["email"] == "admin@aei-demo.org")
    demote_self = client.patch(
        f"/api/v1/admin/users/{admin_row['id']}/role",
        json={"role": "viewer"},
        headers=auth_headers(admin_token),
    )
    assert demote_self.status_code == 400
