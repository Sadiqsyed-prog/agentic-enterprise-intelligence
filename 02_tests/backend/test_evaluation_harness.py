"""Phase 7 tests: executable evaluation harness, RBAC, and metric gates."""

from conftest import auth_headers, login_token
from fastapi.testclient import TestClient


def test_evaluation_endpoint_rbac_and_scorecard(client: TestClient) -> None:
    viewer_token = login_token(client, "viewer@aei-demo.org", "ViewerDemo!2026")
    analyst_token = login_token(client, "analyst@aei-demo.org", "AnalystDemo!2026")

    # Viewer cannot trigger benchmark runs
    deny = client.post("/api/v1/evaluation/run", headers=auth_headers(viewer_token))
    assert deny.status_code == 403

    # Analyst executes full 14-case benchmark
    run_resp = client.post("/api/v1/evaluation/run", headers=auth_headers(analyst_token))
    assert run_resp.status_code == 200, run_resp.text
    data = run_resp.json()
    metrics = data["metrics_json"]

    assert metrics["total_cases"] == 14
    assert metrics["cases_passed"] == 14, f"Failures: {data['details_json']}"
    assert metrics["retrieval_recall_at_k"] >= 0.85
    assert metrics["zero_fabricated_citation_pass_rate"] == 1.0
    assert metrics["sql_policy_accuracy"] == 1.0

    # Latest scorecard endpoint returns the persisted run
    latest = client.get("/api/v1/evaluation/latest", headers=auth_headers(viewer_token))
    assert latest.status_code == 200
    assert latest.json()["id"] == data["id"]
