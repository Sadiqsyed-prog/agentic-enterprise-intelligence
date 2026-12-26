"""Idempotent database bootstrap and synthetic demo data seeding."""

import csv
import logging
from pathlib import Path

from sqlalchemy import (
    Column,
    Float,
    Integer,
    MetaData,
    String,
    Table,
    select,
    text,
)
from sqlalchemy.orm import Session

from app.core.config import SAMPLE_DATA_DIR, get_settings
from app.core.security import hash_password
from app.db.base import Base
from app.db.models import User
from app.db.session import get_analytics_rw_engine, get_app_engine, get_session_factory

logger = logging.getLogger(__name__)


def ensure_app_tables() -> None:
    """Ensure primary application tables and additive columns exist."""
    from sqlalchemy import inspect as sa_inspect

    engine = get_app_engine()
    if engine.dialect.name == "postgresql":
        with engine.begin() as conn:
            conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
    Base.metadata.create_all(bind=engine)
    inspector = sa_inspect(engine)
    if "chat_messages" in inspector.get_table_names():
        cols = {col["name"] for col in inspector.get_columns("chat_messages")}
        if "token_usage_json" not in cols:
            col_type = "JSON" if engine.dialect.name == "postgresql" else "TEXT"
            with engine.begin() as conn:
                conn.execute(
                    text(f"ALTER TABLE chat_messages ADD COLUMN token_usage_json {col_type}")
                )


def seed_demo_users(db: Session) -> dict[str, User]:
    """Create or retrieve clearly labeled synthetic demo accounts when SEED_DEMO_DATA=true."""
    settings = get_settings()
    if not settings.seed_demo_data:
        return {}

    demo_specs = [
        ("admin", settings.demo_admin_email, "Elena Vance", settings.demo_admin_password),
        (
            "analyst",
            settings.demo_analyst_email,
            "Arjun Rao",
            settings.demo_analyst_password,
        ),
        (
            "viewer",
            settings.demo_viewer_email,
            "Maya Patel",
            settings.demo_viewer_password,
        ),
    ]

    users_by_role: dict[str, User] = {}
    for role, email, full_name, password in demo_specs:
        normalized = email.strip().lower()
        existing = db.scalar(select(User).where(User.email == normalized))
        if existing is None:
            existing = User(
                email=normalized,
                full_name=full_name,
                role=role,
                password_hash=hash_password(password),
                is_active=True,
            )
            db.add(existing)
            db.flush()
        users_by_role[role] = existing
    db.commit()
    return users_by_role


def _load_csv_rows(csv_path: Path) -> list[dict[str, str]]:
    with csv_path.open("r", encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def seed_analytics_database() -> None:
    """Populate the five allowlisted synthetic enterprise analytics tables idempotently."""
    datasets_dir = SAMPLE_DATA_DIR / "datasets"
    if not datasets_dir.exists():
        logger.warning("Sample datasets directory not found: %s", datasets_dir)
        return

    engine = get_analytics_rw_engine()
    metadata = MetaData()

    departments = Table(
        "departments",
        metadata,
        Column("dept_id", Integer, primary_key=True),
        Column("name", String(120), nullable=False),
        Column("budget_usd", Float, nullable=False),
        Column("headcount", Integer, nullable=False),
        Column("location", String(80), nullable=False),
    )
    products = Table(
        "products",
        metadata,
        Column("product_id", Integer, primary_key=True),
        Column("sku", String(40), nullable=False),
        Column("name", String(160), nullable=False),
        Column("category", String(80), nullable=False),
        Column("unit_price_usd", Float, nullable=False),
        Column("unit_cost_usd", Float, nullable=False),
        Column("active", Integer, nullable=False),
    )
    customers = Table(
        "customers",
        metadata,
        Column("customer_id", Integer, primary_key=True),
        Column("company_name", String(160), nullable=False),
        Column("segment", String(60), nullable=False),
        Column("region", String(60), nullable=False),
        Column("industry", String(80), nullable=False),
        Column("annual_contract_value", Float, nullable=False),
    )
    sales_orders = Table(
        "sales_orders",
        metadata,
        Column("order_id", Integer, primary_key=True),
        Column("order_date", String(20), nullable=False),
        Column("quarter", String(16), nullable=False),
        Column("customer_id", Integer, nullable=False),
        Column("product_id", Integer, nullable=False),
        Column("dept_id", Integer, nullable=False),
        Column("quantity", Integer, nullable=False),
        Column("gross_revenue_usd", Float, nullable=False),
        Column("discount_pct", Float, nullable=False),
        Column("net_revenue_usd", Float, nullable=False),
        Column("status", String(30), nullable=False),
    )
    support_tickets = Table(
        "support_tickets",
        metadata,
        Column("ticket_id", Integer, primary_key=True),
        Column("created_date", String(20), nullable=False),
        Column("customer_id", Integer, nullable=False),
        Column("category", String(80), nullable=False),
        Column("priority", String(30), nullable=False),
        Column("resolution_hours", Float, nullable=False),
        Column("sla_met", Integer, nullable=False),
        Column("satisfaction_score", Float, nullable=False),
    )

    metadata.create_all(bind=engine)

    order_rows = [
        {
            "order_id": int(r["order_id"]),
            "order_date": r["order_date"],
            "quarter": r["quarter"],
            "customer_id": int(r["customer_id"]),
            "product_id": int(r["product_id"]),
            "dept_id": int(r["dept_id"]),
            "quantity": int(r["quantity"]),
            "gross_revenue_usd": float(r["gross_revenue_usd"]),
            "discount_pct": float(r["discount_pct"]),
            "net_revenue_usd": float(r["net_revenue_usd"]),
            "status": r["status"],
        }
        for r in _load_csv_rows(datasets_dir / "sales_orders.csv")
    ]
    ticket_rows = [
        {
            "ticket_id": int(r["ticket_id"]),
            "created_date": r["created_date"],
            "customer_id": int(r["customer_id"]),
            "category": r["category"],
            "priority": r["priority"],
            "resolution_hours": float(r["resolution_hours"]),
            "sla_met": int(r["sla_met"]),
            "satisfaction_score": float(r["satisfaction_score"]),
        }
        for r in _load_csv_rows(datasets_dir / "support_tickets.csv")
    ]

    with engine.begin() as conn:
        existing = conn.execute(text("SELECT COUNT(*) FROM sales_orders")).scalar() or 0
        if existing >= len(order_rows):
            return

        if existing > 0:
            # Upgrade legacy single-year seed deterministically to the 6-year (2021-2026) dataset
            conn.execute(text("DELETE FROM sales_orders"))
            conn.execute(text("DELETE FROM support_tickets"))
            if order_rows:
                conn.execute(sales_orders.insert(), order_rows)
            if ticket_rows:
                conn.execute(support_tickets.insert(), ticket_rows)
            return

        dept_rows = [
            {
                "dept_id": int(r["dept_id"]),
                "name": r["name"],
                "budget_usd": float(r["budget_usd"]),
                "headcount": int(r["headcount"]),
                "location": r["location"],
            }
            for r in _load_csv_rows(datasets_dir / "departments.csv")
        ]
        product_rows = [
            {
                "product_id": int(r["product_id"]),
                "sku": r["sku"],
                "name": r["name"],
                "category": r["category"],
                "unit_price_usd": float(r["unit_price_usd"]),
                "unit_cost_usd": float(r["unit_cost_usd"]),
                "active": int(r["active"]),
            }
            for r in _load_csv_rows(datasets_dir / "products.csv")
        ]
        customer_rows = [
            {
                "customer_id": int(r["customer_id"]),
                "company_name": r["company_name"],
                "segment": r["segment"],
                "region": r["region"],
                "industry": r["industry"],
                "annual_contract_value": float(r["annual_contract_value"]),
            }
            for r in _load_csv_rows(datasets_dir / "customers.csv")
        ]

        if dept_rows:
            conn.execute(departments.insert(), dept_rows)
        if product_rows:
            conn.execute(products.insert(), product_rows)
        if customer_rows:
            conn.execute(customers.insert(), customer_rows)
        if order_rows:
            conn.execute(sales_orders.insert(), order_rows)
        if ticket_rows:
            conn.execute(support_tickets.insert(), ticket_rows)

        if engine.dialect.name == "postgresql":
            conn.execute(
                text(
                    "GRANT SELECT ON departments, products, customers, "
                    "sales_orders, support_tickets TO aei_readonly"
                )
            )


def run_startup_bootstrap() -> None:
    """Initialize schema, analytics store, demo accounts, and synthetic docs safely on startup."""
    ensure_app_tables()
    seed_analytics_database()
    session_factory = get_session_factory()
    with session_factory() as db:
        users = seed_demo_users(db)
        from app.ingestion.service import seed_demo_documents

        uploader = users.get("analyst") or users.get("admin")
        seed_demo_documents(db, uploader=uploader)
