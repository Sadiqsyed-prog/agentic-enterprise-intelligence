"""Schema-aware NL-to-SQL translator with deterministic safety gate and LLM option."""

import json
import re
from dataclasses import dataclass

from app.agents.llm_provider import call_configured_llm
from app.analytics.schema_policy import render_schema_prompt_summary

_UNSAFE_NL_PATTERNS: list[tuple[re.Pattern[str], str]] = [
    (
        re.compile(
            r"\b(drop\s+table|delete\s+from|truncate\s+table|alter\s+table|"
            r"insert\s+into|update\s+\w+\s+set|grant\s+all|create\s+table|"
            r"pragma\s+|attach\s+database)\b",
            re.IGNORECASE,
        ),
        "Write, DDL, and database administration operations are prohibited on analytics endpoints.",
    ),
    (
        re.compile(
            r"\b(users|password_hash|audit_logs|document_chunks|chat_messages|"
            r"pg_catalog|information_schema|sqlite_master|sqlite_schema)\b",
            re.IGNORECASE,
        ),
        "Requested table or system catalog is outside the 5-table analytics allowlist.",
    ),
]


@dataclass
class NLToSQLCandidate:
    """Drafted SQL candidate or deterministic policy refusal."""

    sql: str | None
    title: str
    chart_type: str  # "bar" | "line" | "table"
    x_key: str | None = None
    y_keys: list[str] | None = None
    refusal_reason: str | None = None
    strategy: str = "deterministic_template"


def detect_unsafe_nl_intent(question: str) -> str | None:
    """Detect clearly unsafe SQL or restricted-schema intent prior to translation."""
    for pattern, reason in _UNSAFE_NL_PATTERNS:
        if pattern.search(question):
            return reason
    return None


def _llm_draft_sql(question: str, dialect: str) -> dict[str, str] | None:
    """Optionally ask active Cloud or Local LLM to draft a read-only SELECT SQL query."""
    system_prompt = (
        "You are a strict read-only SQL generator. Output valid JSON with keys: "
        '{"sql": "<single SELECT query>", "title": "<short title>", '
        '"chart_type": "bar|line|table", "x_key": "<col or null>", "y_key": "<col or null>"}. '
        f"Target SQL dialect: {dialect}. NEVER emit INSERT/UPDATE/DELETE/DROP/SELECT *. "
        "Rules: (1) Always JOIN customers/products/departments when outputting customer, product, "
        "or ticket details so human-readable names (e.g. company_name, product name) appear "
        "instead of bare IDs. (2) Integer flags sla_met and active use 0 or 1. "
        "(3) sales_orders.status values are lowercase ('completed', 'pending', 'refunded'). "
        "(4) sales_orders.quarter spans multi-year periods (2021-Q1 to 2026-Q4); "
        "use substr(quarter, 1, 4) AS year for annual comparisons. "
        "(5) If the question asks about concepts/columns that do not exist in the allowlisted "
        "schema (e.g. 'platform' or 'channel'), output {\"sql\": null, \"title\": \"Unsupported\"} "
        "instead of inventing columns.\n"
        f"Allowlisted schema:\n{render_schema_prompt_summary()}"
    )
    user_prompt = f"Question: {question}\nReturn JSON only."

    res = call_configured_llm(
        user_prompt,
        system_prompt=system_prompt,
        temperature=0.0,
        max_tokens=400,
    )
    if not res:
        return None
    text, _, _ = res
    try:
        cleaned = (
            text.strip()
            .removeprefix("```json")
            .removeprefix("```")
            .removesuffix("```")
            .strip()
        )
        parsed = json.loads(cleaned)
        if (
            isinstance(parsed, dict)
            and isinstance(parsed.get("sql"), str)
            and parsed["sql"].strip()
        ):
            return {k: str(v) for k, v in parsed.items() if v is not None}
    except Exception:
        return None
    return None


def translate_nl_to_sql(question: str, *, dialect: str = "sqlite") -> NLToSQLCandidate:
    """Translate a natural-language analytics question into a candidate SELECT query."""
    cleaned = question.strip()
    unsafe_reason = detect_unsafe_sql_intent_or_raw(cleaned)
    if unsafe_reason:
        return NLToSQLCandidate(
            sql=None,
            title="Policy Refusal",
            chart_type="table",
            refusal_reason=unsafe_reason,
            strategy="policy_refusal",
        )

    # Allow direct SQL testing when explicitly written as SELECT / WITH query.
    if re.match(r"^(SELECT|WITH)\b", cleaned, re.IGNORECASE):
        return NLToSQLCandidate(
            sql=cleaned,
            title="Custom Read-Only SQL Query",
            chart_type="table",
            strategy="direct_sql",
        )

    llm_result = _llm_draft_sql(cleaned, dialect=dialect)
    if llm_result:
        y_key = llm_result.get("y_key")
        return NLToSQLCandidate(
            sql=llm_result["sql"],
            title=llm_result.get("title", "LLM-Drafted Analytics Query"),
            chart_type=llm_result.get("chart_type", "table"),
            x_key=llm_result.get("x_key"),
            y_keys=[y_key] if y_key else None,
            strategy="llm_assisted",
        )

    q = cleaned.lower()

    if any(k in q for k in ("sla", "ticket", "support", "csat", "satisfaction", "breach")):
        if any(k in q for k in ("breach", "failed", "missed", "p1", "customer")):
            return NLToSQLCandidate(
                sql=(
                    "SELECT t.ticket_id, t.created_date, c.company_name, c.segment, "
                    "t.category, t.priority, t.resolution_hours, t.sla_met, t.satisfaction_score "
                    "FROM support_tickets t "
                    "JOIN customers c ON t.customer_id = c.customer_id "
                    "ORDER BY t.sla_met ASC, t.resolution_hours DESC"
                ),
                title="Support Tickets & SLA Compliance Detail",
                chart_type="bar",
                x_key="company_name",
                y_keys=["resolution_hours"],
            )
        return NLToSQLCandidate(
            sql=(
                "SELECT priority, COUNT(ticket_id) AS ticket_count, "
                "SUM(sla_met) AS sla_met_count, "
                "ROUND(100.0 * SUM(sla_met) / COUNT(ticket_id), 1) AS sla_pct, "
                "ROUND(AVG(resolution_hours), 2) AS avg_resolution_hours, "
                "ROUND(AVG(satisfaction_score), 2) AS avg_csat "
                "FROM support_tickets "
                "GROUP BY priority ORDER BY priority ASC"
            ),
            title="Support SLA Compliance by Priority Tier",
            chart_type="bar",
            x_key="priority",
            y_keys=["sla_pct", "avg_resolution_hours"],
        )

    if any(k in q for k in ("region", "apac", "europe", "north america")):
        return NLToSQLCandidate(
            sql=(
                "SELECT c.region, COUNT(o.order_id) AS completed_orders, "
                "ROUND(SUM(o.net_revenue_usd), 2) AS completed_net_revenue_usd "
                "FROM sales_orders o "
                "JOIN customers c ON o.customer_id = c.customer_id "
                "WHERE o.status = 'completed' "
                "GROUP BY c.region ORDER BY completed_net_revenue_usd DESC"
            ),
            title="Completed Net Revenue by Region",
            chart_type="bar",
            x_key="region",
            y_keys=["completed_net_revenue_usd"],
        )

    if any(
        k in q
        for k in (
            "year",
            "annual",
            "yoy",
            "previous year",
            "5 year",
            "five year",
            "multi-year",
            "2021",
            "2022",
            "2023",
            "2024",
        )
    ):
        return NLToSQLCandidate(
            sql=(
                "SELECT substr(quarter, 1, 4) AS fiscal_year, COUNT(order_id) AS completed_orders, "
                "ROUND(SUM(gross_revenue_usd), 2) AS gross_revenue_usd, "
                "ROUND(SUM(net_revenue_usd), 2) AS completed_net_revenue_usd "
                "FROM sales_orders "
                "WHERE status = 'completed' "
                "GROUP BY substr(quarter, 1, 4) ORDER BY fiscal_year ASC"
            ),
            title="Annual Completed Revenue Comparison (2021-2026)",
            chart_type="line",
            x_key="fiscal_year",
            y_keys=["completed_net_revenue_usd"],
        )

    if any(k in q for k in ("quarter", "trend", "q1", "q2", "q3", "q4", "2025", "2026")):
        return NLToSQLCandidate(
            sql=(
                "SELECT quarter, COUNT(order_id) AS completed_orders, "
                "ROUND(SUM(gross_revenue_usd), 2) AS gross_revenue_usd, "
                "ROUND(SUM(net_revenue_usd), 2) AS completed_net_revenue_usd "
                "FROM sales_orders "
                "WHERE status = 'completed' "
                "GROUP BY quarter ORDER BY quarter ASC"
            ),
            title="Quarterly Completed Revenue Trend (2021-2026)",
            chart_type="line",
            x_key="quarter",
            y_keys=["completed_net_revenue_usd"],
        )

    if any(
        k in q
        for k in (
            "product",
            "sku",
            "top selling",
            "best selling",
            "selling best",
            "highest",
            "top item",
        )
    ):
        return NLToSQLCandidate(
            sql=(
                "SELECT p.sku, p.name AS product_name, p.category, "
                "SUM(o.quantity) AS units_sold, "
                "ROUND(SUM(o.net_revenue_usd), 2) AS completed_net_revenue_usd "
                "FROM sales_orders o "
                "JOIN products p ON o.product_id = p.product_id "
                "WHERE o.status = 'completed' "
                "GROUP BY p.sku, p.name, p.category "
                "ORDER BY completed_net_revenue_usd DESC"
            ),
            title="Completed Net Revenue by Product",
            chart_type="bar",
            x_key="product_name",
            y_keys=["completed_net_revenue_usd"],
        )

    if any(k in q for k in ("department", "budget", "headcount", "location", "bengaluru", "pune")):
        return NLToSQLCandidate(
            sql=(
                "SELECT d.name AS department, d.location, d.headcount, d.budget_usd, "
                "ROUND(COALESCE(SUM(o.net_revenue_usd), 0), 2) AS completed_net_revenue_usd "
                "FROM departments d "
                "LEFT JOIN sales_orders o ON d.dept_id = o.dept_id AND o.status = 'completed' "
                "GROUP BY d.dept_id, d.name, d.location, d.headcount, d.budget_usd "
                "ORDER BY completed_net_revenue_usd DESC"
            ),
            title="Department Budgets, Headcount & Attributed Revenue",
            chart_type="bar",
            x_key="department",
            y_keys=["budget_usd", "completed_net_revenue_usd"],
        )

    if any(k in q for k in ("discount", "refund", "pending", "order", "revenue", "sales")):
        if any(k in q for k in ("discount", "refund", "pending", "status")):
            return NLToSQLCandidate(
                sql=(
                    "SELECT o.order_id, o.order_date, o.quarter, c.company_name, "
                    "p.name AS product_name, o.discount_pct, o.net_revenue_usd, o.status "
                    "FROM sales_orders o "
                    "JOIN customers c ON o.customer_id = c.customer_id "
                    "JOIN products p ON o.product_id = p.product_id "
                    "ORDER BY o.discount_pct DESC, o.order_date DESC"
                ),
                title="Sales Orders, Discounts & Status Breakdown",
                chart_type="table",
            )
        return NLToSQLCandidate(
            sql=(
                "SELECT c.region, COUNT(o.order_id) AS completed_orders, "
                "ROUND(SUM(o.net_revenue_usd), 2) AS completed_net_revenue_usd "
                "FROM sales_orders o "
                "JOIN customers c ON o.customer_id = c.customer_id "
                "WHERE o.status = 'completed' "
                "GROUP BY c.region ORDER BY completed_net_revenue_usd DESC"
            ),
            title="Completed Net Revenue by Region",
            chart_type="bar",
            x_key="region",
            y_keys=["completed_net_revenue_usd"],
        )

    if any(k in q for k in ("customer", "account", "acv", "contract", "enterprise", "industry")):
        return NLToSQLCandidate(
            sql=(
                "SELECT c.company_name, c.segment, c.region, c.industry, "
                "c.annual_contract_value, "
                "ROUND(COALESCE(SUM(o.net_revenue_usd), 0), 2) AS completed_spend_usd "
                "FROM customers c "
                "LEFT JOIN sales_orders o "
                "ON c.customer_id = o.customer_id AND o.status = 'completed' "
                "GROUP BY c.customer_id, c.company_name, c.segment, c.region, "
                "c.industry, c.annual_contract_value "
                "ORDER BY c.annual_contract_value DESC"
            ),
            title="Customer Annual Contract Value & Completed Spend",
            chart_type="bar",
            x_key="company_name",
            y_keys=["annual_contract_value", "completed_spend_usd"],
        )

    return NLToSQLCandidate(
        sql=None,
        title="Unsupported Analytics Scope",
        chart_type="table",
        refusal_reason=(
            "Question does not map cleanly to the allowlisted enterprise tables "
            "(departments, products, customers, sales_orders, support_tickets)."
        ),
        strategy="out_of_scope",
    )


def detect_unsafe_sql_intent_or_raw(question: str) -> str | None:
    """Wrapper checking unsafe NL phrases while allowing safe explicit SELECT prefixes."""
    return detect_unsafe_nl_intent(question)
