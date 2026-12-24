"""Pydantic schemas for analytics KPIs, schema browser, and safe NL-to-SQL."""

from typing import Any

from pydantic import BaseModel, Field


class AnalyticsTableSchemaOut(BaseModel):
    table_name: str
    description: str
    columns: list[str]


class AnalyticsSchemaResponse(BaseModel):
    tables: list[AnalyticsTableSchemaOut]
    forbidden_tables: list[str]
    max_rows: int
    statement_timeout_ms: int
    sample_questions: list[str]


class AnalyticsQueryRequest(BaseModel):
    question: str = Field(min_length=2, max_length=2000)


class ChartSpec(BaseModel):
    chart_type: str
    title: str
    x_key: str | None = None
    y_keys: list[str] = Field(default_factory=list)


class AnalyticsQueryResponse(BaseModel):
    status: str  # "executed" | "refused" | "unsupported"
    question: str
    generated_sql: str | None = None
    referenced_tables: list[str] = Field(default_factory=list)
    columns: list[str] = Field(default_factory=list)
    rows: list[dict[str, Any]] = Field(default_factory=list)
    row_count: int = 0
    refusal_reason: str | None = None
    chart_spec: ChartSpec | None = None
    execution_ms: float = 0.0
    strategy: str = "deterministic_template"


class BarDrilldownItem(BaseModel):
    subtitle: str
    metric_label: str
    unit: str = "number"  # "usd" | "pct" | "number"
    series: list[dict[str, Any]] = Field(default_factory=list)
    footer: str = ""


class AnalyticsOverviewResponse(BaseModel):
    is_synthetic_demo_data: bool = True
    kpis: dict[str, Any]
    revenue_by_quarter: list[dict[str, Any]]
    revenue_by_region: list[dict[str, Any]]
    revenue_by_product: list[dict[str, Any]]
    sla_by_priority: list[dict[str, Any]]
    recent_orders: list[dict[str, Any]]
    bar_drilldowns: dict[str, BarDrilldownItem] = Field(default_factory=dict)
