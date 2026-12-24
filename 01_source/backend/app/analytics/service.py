"""Safe read-only analytics execution, timeout enforcement, and KPI service."""

import sqlite3
import time
from typing import Any

from fastapi import Request
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.admin.audit import record_audit_event
from app.analytics.nl_to_sql import translate_nl_to_sql
from app.analytics.schema_policy import (
    ALLOWED_ANALYTICS_SCHEMA,
    FORBIDDEN_TABLES_AND_SCHEMAS,
    TABLE_DESCRIPTIONS,
)
from app.analytics.schemas import (
    AnalyticsOverviewResponse,
    AnalyticsQueryResponse,
    AnalyticsSchemaResponse,
    AnalyticsTableSchemaOut,
    BarDrilldownItem,
    ChartSpec,
)
from app.analytics.sql_validator import validate_readonly_sql
from app.core.config import get_settings
from app.db.models import User
from app.db.session import open_readonly_analytics_connection


def _run_readonly_sql(
    sanitized_sql: str, timeout_ms: int
) -> tuple[list[str], list[dict[str, Any]]]:
    """Execute validated SELECT SQL over the least-privilege read-only analytics connection."""
    conn = open_readonly_analytics_connection()
    try:
        if isinstance(conn, sqlite3.Connection):
            deadline = time.monotonic() + (timeout_ms / 1000.0)

            def _progress_handler() -> int:
                return 1 if time.monotonic() > deadline else 0

            conn.set_progress_handler(_progress_handler, 5000)
            try:
                cursor = conn.execute(sanitized_sql)
                columns = [desc[0] for desc in (cursor.description or [])]
                fetched = cursor.fetchall()
                rows = [dict(zip(columns, tuple(row), strict=True)) for row in fetched]
                return columns, rows
            finally:
                conn.set_progress_handler(None, 0)
        else:
            assert isinstance(conn, Session)
            result = conn.execute(text(sanitized_sql))
            columns = list(result.keys())
            rows = [dict(zip(columns, row, strict=True)) for row in result.fetchall()]
            return columns, rows
    finally:
        conn.close()


def _infer_chart_spec(
    *,
    title: str,
    preferred_type: str,
    x_key: str | None,
    y_keys: list[str] | None,
    columns: list[str],
    rows: list[dict[str, Any]],
) -> ChartSpec | None:
    if not rows or not columns:
        return None
    if x_key and x_key in columns and y_keys:
        valid_y = [k for k in y_keys if k in columns]
        if valid_y:
            return ChartSpec(chart_type=preferred_type, title=title, x_key=x_key, y_keys=valid_y)
    # Infer generically from first string column + numeric columns.
    first_row = rows[0]
    str_cols = [c for c in columns if isinstance(first_row.get(c), str)]
    num_cols = [
        c
        for c in columns
        if isinstance(first_row.get(c), (int, float))
        and not c.endswith("_id")
        and c not in {"sla_met", "active"}
    ]
    if str_cols and num_cols:
        chart_type = "line" if "quarter" in str_cols[0] else "bar"
        return ChartSpec(
            chart_type=chart_type,
            title=title,
            x_key=str_cols[0],
            y_keys=num_cols[:2],
        )
    return ChartSpec(chart_type="table", title=title)


def execute_analytics_question(
    app_db: Session,
    *,
    question: str,
    user: User | None,
    request: Request | None = None,
) -> AnalyticsQueryResponse:
    """Translate natural language (or direct SELECT), validate AST, and execute read-only."""
    settings = get_settings()
    t0 = time.perf_counter()
    db_url = settings.resolved_analytics_database_url
    dialect = "postgres" if db_url.startswith("postgres") else "sqlite"

    candidate = translate_nl_to_sql(question, dialect=dialect)
    if candidate.sql is None:
        status_label = "refused" if candidate.strategy == "policy_refusal" else "unsupported"
        if user is not None:
            record_audit_event(
                app_db,
                action="sql.refused" if status_label == "refused" else "sql.unsupported",
                resource_type="analytics_sql",
                status="refused",
                user=user,
                details={
                    "reason": candidate.refusal_reason,
                    "strategy": candidate.strategy,
                },
                request=request,
            )
        return AnalyticsQueryResponse(
            status=status_label,
            question=question,
            refusal_reason=candidate.refusal_reason,
            execution_ms=round((time.perf_counter() - t0) * 1000, 2),
            strategy=candidate.strategy,
        )

    validation = validate_readonly_sql(
        candidate.sql,
        dialect=dialect,
        max_rows=settings.analytics_max_rows,
    )
    if not validation.is_valid or not validation.sanitized_sql:
        if user is not None:
            record_audit_event(
                app_db,
                action="sql.refused",
                resource_type="analytics_sql",
                status="refused",
                user=user,
                details={
                    "violation_code": validation.violation_code,
                    "reason": validation.reason,
                },
                request=request,
            )
        return AnalyticsQueryResponse(
            status="refused",
            question=question,
            refusal_reason=validation.reason,
            execution_ms=round((time.perf_counter() - t0) * 1000, 2),
            strategy=candidate.strategy,
        )

    columns, rows = _run_readonly_sql(
        validation.sanitized_sql,
        timeout_ms=settings.analytics_statement_timeout_ms,
    )
    elapsed_ms = round((time.perf_counter() - t0) * 1000, 2)

    if user is not None:
        record_audit_event(
            app_db,
            action="sql.executed",
            resource_type="analytics_sql",
            status="success",
            user=user,
            details={
                "tables": validation.referenced_tables,
                "row_count": len(rows),
                "execution_ms": elapsed_ms,
            },
            request=request,
        )

    chart_spec = _infer_chart_spec(
        title=candidate.title,
        preferred_type=candidate.chart_type,
        x_key=candidate.x_key,
        y_keys=candidate.y_keys,
        columns=columns,
        rows=rows,
    )

    return AnalyticsQueryResponse(
        status="executed",
        question=question,
        generated_sql=validation.sanitized_sql,
        referenced_tables=validation.referenced_tables,
        columns=columns,
        rows=rows,
        row_count=len(rows),
        chart_spec=chart_spec,
        execution_ms=elapsed_ms,
        strategy=candidate.strategy,
    )


def get_schema_metadata() -> AnalyticsSchemaResponse:
    """Return allowlisted schema metadata for UI exploration."""
    settings = get_settings()
    tables = [
        AnalyticsTableSchemaOut(
            table_name=tbl,
            description=TABLE_DESCRIPTIONS[tbl],
            columns=sorted(cols),
        )
        for tbl, cols in ALLOWED_ANALYTICS_SCHEMA.items()
    ]
    return AnalyticsSchemaResponse(
        tables=tables,
        forbidden_tables=sorted(FORBIDDEN_TABLES_AND_SCHEMAS),
        max_rows=settings.analytics_max_rows,
        statement_timeout_ms=settings.analytics_statement_timeout_ms,
        sample_questions=[
            "Show completed net revenue by region",
            "Show quarterly completed revenue trend across 2025 and 2026",
            "Which products generated the highest completed net revenue?",
            "Compare department budgets, headcount, and attributed revenue",
            "Show support SLA compliance and average resolution hours by priority tier",
        ],
    )


def _build_bar_drilldowns(timeout_ms: int) -> dict[str, BarDrilldownItem]:
    """Build read-only drilldown mini-series keyed by category, region, SKU, and tier."""
    drilldowns: dict[str, BarDrilldownItem] = {}

    _, cat_quarter = _run_readonly_sql(
        "SELECT p.category, o.quarter, ROUND(SUM(o.net_revenue_usd), 2) AS net_revenue_usd "
        "FROM sales_orders o JOIN products p ON o.product_id = p.product_id "
        "WHERE o.status = 'completed' "
        "GROUP BY p.category, o.quarter ORDER BY o.quarter ASC LIMIT 250",
        timeout_ms,
    )
    _, cat_products = _run_readonly_sql(
        "SELECT p.category, p.sku, p.name AS product_name, p.unit_price_usd, p.active, "
        "COALESCE(SUM(CASE WHEN o.status = 'completed' "
        "THEN o.quantity ELSE 0 END), 0) AS units_sold, "
        "ROUND(COALESCE(SUM(CASE WHEN o.status = 'completed' "
        "THEN o.net_revenue_usd ELSE 0 END), 0), 2) AS net_revenue_usd "
        "FROM products p LEFT JOIN sales_orders o ON p.product_id = o.product_id "
        "GROUP BY p.category, p.sku, p.name, p.unit_price_usd, p.active "
        "ORDER BY net_revenue_usd DESC LIMIT 100",
        timeout_ms,
    )
    _, reg_quarter = _run_readonly_sql(
        "SELECT c.region, o.quarter, ROUND(SUM(o.net_revenue_usd), 2) AS net_revenue_usd, "
        "COUNT(o.order_id) AS orders "
        "FROM sales_orders o JOIN customers c ON o.customer_id = c.customer_id "
        "WHERE o.status = 'completed' "
        "GROUP BY c.region, o.quarter ORDER BY o.quarter ASC LIMIT 250",
        timeout_ms,
    )
    _, prod_quarter = _run_readonly_sql(
        "SELECT p.sku, p.name AS product_name, p.unit_price_usd, o.quarter, "
        "ROUND(COALESCE(SUM(o.net_revenue_usd), 0), 2) AS net_revenue_usd, "
        "COALESCE(SUM(o.quantity), 0) AS units_sold "
        "FROM products p LEFT JOIN sales_orders o "
        "ON p.product_id = o.product_id AND o.status = 'completed' "
        "GROUP BY p.sku, p.name, p.unit_price_usd, o.quarter ORDER BY o.quarter ASC LIMIT 250",
        timeout_ms,
    )
    _, prio_cat = _run_readonly_sql(
        "SELECT priority, category, COUNT(ticket_id) AS tickets, "
        "ROUND(100.0 * SUM(sla_met) / MAX(COUNT(ticket_id), 1), 1) AS sla_pct, "
        "ROUND(AVG(resolution_hours), 2) AS avg_resolution_hours "
        "FROM support_tickets GROUP BY priority, category ORDER BY tickets DESC LIMIT 100",
        timeout_ms,
    )

    cat_prods_map: dict[str, list[dict[str, Any]]] = {}
    for row in cat_products:
        cat_prods_map.setdefault(str(row["category"]), []).append(row)

    cat_q_map: dict[str, list[dict[str, Any]]] = {}
    for row in cat_quarter:
        cat_q_map.setdefault(str(row["category"]), []).append(row)

    for cat, prods in cat_prods_map.items():
        q_rows = cat_q_map.get(cat, [])
        active_names = [str(p["product_name"]) for p in prods if int(p["active"]) == 1]
        total_rev = sum(float(p["net_revenue_usd"]) for p in prods)
        series = (
            [
                {
                    "label": str(r["quarter"]).replace("FY2025-", ""),
                    "value": float(r["net_revenue_usd"]),
                }
                for r in q_rows
            ]
            if q_rows
            else [{"label": str(p["sku"]), "value": float(p["unit_price_usd"])} for p in prods]
        )
        lead_name = active_names[0] if active_names else prods[0]["product_name"]
        drilldowns[f"category:{cat}"] = BarDrilldownItem(
            subtitle="Quarterly Revenue" if q_rows else "Catalog Unit Price",
            metric_label="Net Revenue" if q_rows else "List Price",
            unit="usd",
            series=series,
            footer=f"{lead_name} · ${total_rev:,.0f} net rev",
        )

    reg_q_map: dict[str, list[dict[str, Any]]] = {}
    for row in reg_quarter:
        reg_q_map.setdefault(str(row["region"]), []).append(row)
    for region, rows in reg_q_map.items():
        orders_total = sum(int(r["orders"]) for r in rows)
        rev_total = sum(float(r["net_revenue_usd"]) for r in rows)
        drilldowns[f"region:{region}"] = BarDrilldownItem(
            subtitle="Quarterly Trend",
            metric_label="Net Revenue",
            unit="usd",
            series=[
                {
                    "label": str(r["quarter"]).replace("FY2025-", ""),
                    "value": float(r["net_revenue_usd"]),
                }
                for r in rows
            ],
            footer=f"{orders_total} orders · ${rev_total:,.0f} total",
        )

    prod_q_map: dict[str, list[dict[str, Any]]] = {}
    for row in prod_quarter:
        if row["quarter"] is not None:
            prod_q_map.setdefault(str(row["sku"]), []).append(row)
    for sku, rows in prod_q_map.items():
        units_total = sum(int(r["units_sold"]) for r in rows)
        drilldowns[f"sku:{sku}"] = BarDrilldownItem(
            subtitle=str(rows[0]["product_name"]),
            metric_label="Net Revenue",
            unit="usd",
            series=[
                {
                    "label": str(r["quarter"]).replace("FY2025-", ""),
                    "value": float(r["net_revenue_usd"]),
                }
                for r in rows
            ],
            footer=f"{units_total} units · ${float(rows[0]['unit_price_usd']):,.0f}/unit",
        )

    prio_map: dict[str, list[dict[str, Any]]] = {}
    for row in prio_cat:
        prio_map.setdefault(str(row["priority"]), []).append(row)
    for prio, rows in prio_map.items():
        avg_hrs = sum(float(r["avg_resolution_hours"]) for r in rows) / max(len(rows), 1)
        total_tix = sum(int(r["tickets"]) for r in rows)
        drilldowns[f"priority:{prio}"] = BarDrilldownItem(
            subtitle="SLA % by Queue",
            metric_label="SLA %",
            unit="pct",
            series=[
                {"label": str(r["category"])[:10], "value": float(r["sla_pct"])}
                for r in rows
            ],
            footer=f"{total_tix} tickets · {avg_hrs:.1f}h avg resolve",
        )

    return drilldowns


def get_analytics_overview() -> AnalyticsOverviewResponse:
    """Fetch dashboard KPIs and chart series via the read-only analytics engine."""
    settings = get_settings()
    timeout_ms = settings.analytics_statement_timeout_ms

    _, kpi_orders = _run_readonly_sql(
        "SELECT COUNT(order_id) AS completed_orders, "
        "ROUND(COALESCE(SUM(net_revenue_usd), 0), 2) AS completed_net_revenue_usd, "
        "ROUND(COALESCE(AVG(discount_pct), 0), 2) AS avg_discount_pct "
        "FROM sales_orders WHERE status = 'completed' LIMIT 1",
        timeout_ms,
    )
    _, kpi_tickets = _run_readonly_sql(
        "SELECT COUNT(ticket_id) AS total_tickets, "
        "ROUND(100.0 * COALESCE(SUM(sla_met), 0) / MAX(COUNT(ticket_id), 1), 1) AS sla_pct, "
        "ROUND(COALESCE(AVG(satisfaction_score), 0), 2) AS avg_csat "
        "FROM support_tickets LIMIT 1",
        timeout_ms,
    )
    _, kpi_customers = _run_readonly_sql(
        "SELECT COUNT(customer_id) AS customer_count, "
        "ROUND(COALESCE(SUM(annual_contract_value), 0), 2) AS total_acv_usd "
        "FROM customers LIMIT 1",
        timeout_ms,
    )

    _, rev_quarter = _run_readonly_sql(
        "SELECT quarter, COUNT(order_id) AS orders, "
        "ROUND(SUM(net_revenue_usd), 2) AS net_revenue_usd "
        "FROM sales_orders WHERE status = 'completed' "
        "GROUP BY quarter ORDER BY quarter ASC LIMIT 100",
        timeout_ms,
    )
    _, rev_region = _run_readonly_sql(
        "SELECT c.region, COUNT(o.order_id) AS orders, "
        "ROUND(SUM(o.net_revenue_usd), 2) AS net_revenue_usd "
        "FROM sales_orders o JOIN customers c ON o.customer_id = c.customer_id "
        "WHERE o.status = 'completed' "
        "GROUP BY c.region ORDER BY net_revenue_usd DESC LIMIT 20",
        timeout_ms,
    )
    _, rev_product = _run_readonly_sql(
        "SELECT p.name AS product_name, p.sku, SUM(o.quantity) AS units_sold, "
        "ROUND(SUM(o.net_revenue_usd), 2) AS net_revenue_usd "
        "FROM sales_orders o JOIN products p ON o.product_id = p.product_id "
        "WHERE o.status = 'completed' "
        "GROUP BY p.name, p.sku ORDER BY net_revenue_usd DESC LIMIT 20",
        timeout_ms,
    )
    _, sla_priority = _run_readonly_sql(
        "SELECT priority, COUNT(ticket_id) AS tickets, SUM(sla_met) AS sla_met_count, "
        "ROUND(100.0 * SUM(sla_met) / COUNT(ticket_id), 1) AS sla_pct, "
        "ROUND(AVG(resolution_hours), 2) AS avg_resolution_hours "
        "FROM support_tickets GROUP BY priority ORDER BY priority ASC LIMIT 20",
        timeout_ms,
    )
    _, recent_orders = _run_readonly_sql(
        "SELECT o.order_id, o.order_date, o.quarter, c.company_name, c.region, "
        "p.name AS product_name, o.discount_pct, o.net_revenue_usd, o.status "
        "FROM sales_orders o "
        "JOIN customers c ON o.customer_id = c.customer_id "
        "JOIN products p ON o.product_id = p.product_id "
        "ORDER BY o.order_date DESC LIMIT 20",
        timeout_ms,
    )

    kpis = {
        **(kpi_orders[0] if kpi_orders else {}),
        **(kpi_tickets[0] if kpi_tickets else {}),
        **(kpi_customers[0] if kpi_customers else {}),
    }

    return AnalyticsOverviewResponse(
        is_synthetic_demo_data=True,
        kpis=kpis,
        revenue_by_quarter=rev_quarter,
        revenue_by_region=rev_region,
        revenue_by_product=rev_product,
        sla_by_priority=sla_priority,
        recent_orders=recent_orders,
        bar_drilldowns=_build_bar_drilldowns(timeout_ms),
    )
