"""Live end-to-end verification launching real Uvicorn backend + Vite preview frontend."""

import os
import shutil
import subprocess
import tempfile
import time
from pathlib import Path

import httpx

REPO_ROOT = Path(__file__).resolve().parents[2]
BACKEND_DIR = REPO_ROOT / "01_source" / "backend"
FRONTEND_DIR = REPO_ROOT / "01_source" / "frontend"
PYTHON_EXE = BACKEND_DIR / ".venv" / "Scripts" / "python.exe"


def wait_for_http(url: str, timeout_s: float = 20.0) -> None:
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        try:
            r = httpx.get(url, timeout=2.0)
            if r.status_code == 200:
                return
        except httpx.HTTPError:
            time.sleep(0.4)
            continue
        time.sleep(0.4)
    raise RuntimeError(f"Service did not become ready at {url} within {timeout_s}s")


def main() -> int:
    npm_cmd = shutil.which("npm.cmd") or shutil.which("npm")
    if not npm_cmd:
        raise RuntimeError("npm executable not found on PATH.")

    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmpdir:
        tmp = Path(tmpdir)
        env = dict(os.environ)
        env["APP_ENV"] = "development"
        env["DATABASE_URL"] = f"sqlite:///{(tmp / 'live_app.db').as_posix()}"
        env["ANALYTICS_DATABASE_URL"] = f"sqlite:///{(tmp / 'live_analytics.db').as_posix()}"
        env["UPLOAD_STORAGE_DIR"] = str(tmp / "uploads")
        env["SEED_DEMO_DATA"] = "true"
        env["LLM_PROVIDER"] = "deterministic_offline"
        env["EMBEDDING_PROVIDER"] = "local_hash"

        backend_proc = subprocess.Popen(  # noqa: S603
            [
                str(PYTHON_EXE),
                "-m",
                "uvicorn",
                "app.main:app",
                "--host",
                "127.0.0.1",
                "--port",
                "8011",
            ],
            cwd=str(BACKEND_DIR),
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
        )
        frontend_proc = subprocess.Popen(  # noqa: S603
            [npm_cmd, "run", "preview", "--", "--host", "127.0.0.1", "--port", "4173"],
            cwd=str(FRONTEND_DIR),
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
        )

        try:
            wait_for_http("http://127.0.0.1:8011/api/v1/health", timeout_s=25.0)
            wait_for_http("http://127.0.0.1:4173/", timeout_s=20.0)

            with httpx.Client(base_url="http://127.0.0.1:8011/api/v1", timeout=15.0) as client:
                health = client.get("/health").json()
                assert health["status"] == "ok", health
                assert health["document_count"] == 6, health

                login = client.post(
                    "/auth/login",
                    json={"email": "admin@aei-demo.org", "password": "AdminDemo!2026"},
                )
                assert login.status_code == 200, login.text
                token = login.json()["access_token"]
                headers = {"Authorization": f"Bearer {token}"}

                chat = client.post(
                    "/chat/query",
                    headers=headers,
                    json={
                        "question": (
                            "Summarize our APAC expansion strategy and compare completed "
                            "net revenue by region."
                        ),
                        "mode": "auto",
                    },
                )
                assert chat.status_code == 200, chat.text
                chat_data = chat.json()
                assert chat_data["grounding_status"] == "grounded"
                assert chat_data["sql_result"]["status"] == "executed"

                refused = client.post(
                    "/analytics/query",
                    headers=headers,
                    json={"question": "DROP TABLE sales_orders;"},
                )
                assert refused.status_code == 200
                assert refused.json()["status"] == "refused"

                pdf = client.post(
                    "/reports/export",
                    headers=headers,
                    json={"format": "pdf", "message_id": chat_data["message_id"]},
                )
                assert pdf.status_code == 200
                assert pdf.content.startswith(b"%PDF")

                ev = client.post("/evaluation/run", headers=headers)
                assert ev.status_code == 200
                assert ev.json()["metrics_json"]["cases_passed"] == 14

                logs = client.get("/admin/audit-logs", headers=headers)
                assert logs.status_code == 200
                assert len(logs.json()) >= 4

            fe_resp = httpx.get("http://127.0.0.1:4173/", timeout=5.0)
            assert fe_resp.status_code == 200
            assert "ApexCloud Intelligence" in fe_resp.text

            print("LIVE E2E VERIFICATION PASSED:")
            print("  - Health: ok (6 seeded documents)")
            print("  - Hybrid LangGraph query: grounded + SQL executed")
            print("  - Unsafe SQL refusal + PDF export + 14/14 evaluation + Audit trail: verified")
            print("  - Frontend Vite preview HTTP 200: verified")
            return 0
        finally:
            backend_proc.terminate()
            frontend_proc.terminate()
            try:
                backend_proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                backend_proc.kill()
            try:
                frontend_proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                frontend_proc.kill()


if __name__ == "__main__":
    raise SystemExit(main())
