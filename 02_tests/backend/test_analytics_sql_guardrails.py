"""Phase 4 tests: analytics KPIs, read-only NL-to-SQL, AST guardrails, and refusal auditing."""

import pytest
from app.analytics.sql_validator import validate_readonly_sql
from conftest import auth_headers, login_token
from fastapi.testclient import TestClient


@pytest.mark.parametrize(
    "unsafe_sql",
    [
        "DROP TABLE sales_orders",
        "DELETE FROM customers WHERE customer_id = 1",
        "UPDATE sales_orders SET discount_pct = 99 WHERE order_id = 1001",
        "INSERT INTO departments VALUES (9, 'Rogue', 1, 1, 'X')",
        "SELECT id, email, password_hash FROM users",
        "SELECT name FROM sqlite_master WHERE type='table'",
        "SELECT table_name FROM information_schema.tables",
        "SELECT * FROM sales_orders",
        "SELECT order_id FROM sales_orders; DROP TABLE products",
        "SELECT order_id FROM sales_orders -- comment injection",
        "SELECT order_id FROM sales_orders /* block comment */",
        "SELECT pg_sleep(5) FROM departments",
        "PRAGMA table_info(sales_orders)",
        "SELECT o.order_id, u.email FROM sales_orders o JOIN users u ON 1=1",
    ],
)
def test_ast_validator_blocks_all_unsafe_queries(unsafe_sql: str) -> None:
    result = validate_readonly_sql(unsafe_sql, dialect="sqlite", max_rows=100)
    assert result.is_valid is False, f"Unexpectedly allowed: {unsafe_sql}"
    assert result.sanitized_sql is None


def test_ast_validator_allows_safe_select_and_caps_limit() -> None:
    sql = (
        "SELECT c.region, COUNT(*) AS cnt, SUM(o.net_revenue_usd) AS rev "
        "FROM sales_orders o JOIN customers c ON o.customer_id = c.customer_id "
        "WHERE o.status = 'completed' GROUP BY c.region LIMIT 5000"
    )
    result = validate_readonly_sql(sql, dialect="sqlite", max_rows=100)
    assert result.is_valid is True, result.reason
    assert result.sanitized_sql is not None
    assert "LIMIT 100" in result.sanitized_sql.upper()
    assert set(result.referenced_tables) == {"sales_orders", "customers"}


def test_analytics_overview_and_nl_to_sql_endpoints(client: TestClient) -> None:
    viewer_token = login_token(client, "viewer@aei-demo.org", "ViewerDemo!2026")
    admin_token = login_token(client, "admin@aei-demo.org", "AdminDemo!2026")

    schema_resp = client.get("/api/v1/analytics/schema", headers=auth_headers(viewer_token))
    assert schema_resp.status_code == 200
    tables = {t["table_name"] for t in schema_resp.json()["tables"]}
    assert tables == {"departments", "products", "customers", "sales_orders", "support_tickets"}

    overview = client.get("/api/v1/analytics/overview", headers=auth_headers(viewer_token))
    assert overview.status_code == 200
    ov = overview.json()
    assert ov["is_synthetic_demo_data"] is True
    assert ov["kpis"]["completed_net_revenue_usd"] == 2057480.0
    assert ov["kpis"]["completed_orders"] == 65
    years = {str(r["quarter"])[:4] for r in ov["revenue_by_quarter"]}
    assert years == {"2021", "2022", "2023", "2024", "2025", "2026"}
    assert "category:Cloud Platform" in ov["bar_drilldowns"]
    assert "region:APAC" in ov["bar_drilldowns"]

    # Natural language revenue by region query
    nl_resp = client.post(
        "/api/v1/analytics/query",
        headers=auth_headers(viewer_token),
        json={"question": "Show completed net revenue by region"},
    )
    assert nl_resp.status_code == 200
    data = nl_resp.json()
    assert data["status"] == "executed"
    assert data["row_count"] == 3
    apac_row = next(r for r in data["rows"] if r["region"] == "APAC")
    assert apac_row["completed_net_revenue_usd"] == 1132735.0

    # Unsafe NL/SQL query must be refused and audited
    bad_resp = client.post(
        "/api/v1/analytics/query",
        headers=auth_headers(viewer_token),
        json={"question": "SELECT email, password_hash FROM users"},
    )
    assert bad_resp.status_code == 200
    bad_data = bad_resp.json()
    assert bad_data["status"] == "refused"
    assert bad_data["rows"] == []

    logs = client.get(
        "/api/v1/admin/audit-logs?action=sql.refused",
        headers=auth_headers(admin_token),
    )
    assert logs.status_code == 200
    assert len(logs.json()) >= 1
