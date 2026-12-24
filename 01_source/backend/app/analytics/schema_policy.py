"""Canonical allowlist policy for the read-only enterprise analytics schema."""

ALLOWED_ANALYTICS_SCHEMA: dict[str, set[str]] = {
    "departments": {
        "dept_id",
        "name",
        "budget_usd",
        "headcount",
        "location",
    },
    "products": {
        "product_id",
        "sku",
        "name",
        "category",
        "unit_price_usd",
        "unit_cost_usd",
        "active",
    },
    "customers": {
        "customer_id",
        "company_name",
        "segment",
        "region",
        "industry",
        "annual_contract_value",
    },
    "sales_orders": {
        "order_id",
        "order_date",
        "quarter",
        "customer_id",
        "product_id",
        "dept_id",
        "quantity",
        "gross_revenue_usd",
        "discount_pct",
        "net_revenue_usd",
        "status",
    },
    "support_tickets": {
        "ticket_id",
        "created_date",
        "customer_id",
        "category",
        "priority",
        "resolution_hours",
        "sla_met",
        "satisfaction_score",
    },
}

TABLE_DESCRIPTIONS: dict[str, str] = {
    "departments": "Enterprise organizational units, budgets, headcounts, and cities.",
    "products": "Software & support SKU catalog with list price, unit cost, and active flag.",
    "customers": "Enterprise and Mid-Market customer accounts across regions and industries.",
    "sales_orders": "Order facts with quarter, quantities, discounts, net revenue, and status.",
    "support_tickets": "Customer support tickets with priority tier, resolution hours, SLA, CSAT.",
}

FORBIDDEN_TABLES_AND_SCHEMAS: set[str] = {
    "users",
    "audit_logs",
    "documents",
    "document_chunks",
    "chat_sessions",
    "chat_messages",
    "evaluation_runs",
    "alembic_version",
    "pg_catalog",
    "information_schema",
    "pg_toast",
    "sqlite_master",
    "sqlite_schema",
    "sqlite_temp_master",
    "sqlite_temp_schema",
}

BLOCKED_SQL_FUNCTIONS: set[str] = {
    "pg_sleep",
    "sleep",
    "pg_read_file",
    "pg_read_binary_file",
    "pg_ls_dir",
    "lo_import",
    "lo_export",
    "dblink",
    "dblink_exec",
    "query_to_xml",
    "load_extension",
    "fts3_tokenizer",
    "randomblob",
    "zeroblob",
}


def render_schema_prompt_summary() -> str:
    """Format allowlisted tables, columns, and canonical categorical values for SQL prompts."""
    lines = []
    for table, cols in ALLOWED_ANALYTICS_SCHEMA.items():
        ordered = ", ".join(sorted(cols))
        lines.append(f"- {table}({ordered}): {TABLE_DESCRIPTIONS[table]}")
    lines.append(
        "Canonical column values: "
        "support_tickets.priority in ('P1-Critical', 'P2-High', 'P3-Medium'); "
        "sales_orders.status in ('completed', 'pending', 'refunded'); "
        "customers.region in ('APAC', 'North America', 'Europe'); "
        "customers.segment in ('Enterprise', 'Mid-Market'); "
        "integer flags sla_met and active in (0, 1)."
    )
    return "\n".join(lines)
