"""Database engines and session factories for primary app DB and read-only analytics DB."""

import sqlite3
from collections.abc import Generator
from functools import lru_cache
from pathlib import Path

from sqlalchemy import Engine, create_engine, event, text
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import get_settings


def _configure_sqlite_pragma(engine: Engine, *, read_only: bool = False) -> None:
    @event.listens_for(engine, "connect")
    def _set_sqlite_pragmas(dbapi_conn, _connection_record) -> None:  # type: ignore[no-untyped-def]
        cursor = dbapi_conn.cursor()
        cursor.execute("PRAGMA foreign_keys=ON;")
        if read_only:
            cursor.execute("PRAGMA query_only=ON;")
        cursor.close()


@lru_cache(maxsize=1)
def get_app_engine() -> Engine:
    """Create or return the primary application SQLAlchemy engine."""
    settings = get_settings()
    url = settings.resolved_database_url
    connect_args: dict[str, object] = {}
    if url.startswith("sqlite"):
        connect_args["check_same_thread"] = False
    engine = create_engine(url, connect_args=connect_args, pool_pre_ping=True)
    if url.startswith("sqlite"):
        _configure_sqlite_pragma(engine, read_only=False)
    return engine


@lru_cache(maxsize=1)
def get_session_factory() -> sessionmaker[Session]:
    """Return primary application session factory."""
    return sessionmaker(bind=get_app_engine(), autocommit=False, autoflush=False)


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency yielding an application DB session."""
    session = get_session_factory()()
    try:
        yield session
    finally:
        session.close()


@lru_cache(maxsize=1)
def get_analytics_rw_engine() -> Engine:
    """Engine used ONLY by startup/seed routines to populate demo analytics tables.

    On PostgreSQL, `ANALYTICS_DATABASE_URL` uses the least-privilege `aei_readonly` role,
    so table creation and seeding execute via the primary read-write application engine.
    """
    settings = get_settings()
    url = settings.resolved_analytics_database_url
    if not url.startswith("sqlite"):
        return get_app_engine()
    connect_args: dict[str, object] = {"check_same_thread": False}
    engine = create_engine(url, connect_args=connect_args, pool_pre_ping=True)
    _configure_sqlite_pragma(engine, read_only=False)
    return engine


def open_readonly_analytics_connection() -> sqlite3.Connection | Session:
    """Open a strict least-privilege read-only connection for NL-to-SQL execution.

    For SQLite: uses `file:<path>?mode=ro` URI + `PRAGMA query_only=ON`.
    For PostgreSQL: yields a SQLAlchemy Session configured with READ ONLY transaction
    and `statement_timeout`.
    """
    settings = get_settings()
    url = settings.resolved_analytics_database_url
    if url.startswith("sqlite:///"):
        raw_path = url[len("sqlite:///") :]
        db_path = Path(raw_path).resolve()
        uri = f"{db_path.as_uri()}?mode=ro"
        timeout_sec = settings.analytics_statement_timeout_ms / 1000
        conn = sqlite3.connect(uri, uri=True, timeout=timeout_sec)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA query_only=ON;")
        return conn

    ro_engine = create_engine(url, pool_pre_ping=True)
    session = Session(bind=ro_engine)
    session.execute(text("SET TRANSACTION READ ONLY"))
    session.execute(
        text(f"SET LOCAL statement_timeout = {int(settings.analytics_statement_timeout_ms)}")
    )
    return session


def clear_engine_caches() -> None:
    """Dispose and clear cached engines (used in test/eval fixtures on Windows)."""
    if get_app_engine.cache_info().currsize:
        get_app_engine().dispose()
    if get_analytics_rw_engine.cache_info().currsize:
        get_analytics_rw_engine().dispose()
    get_app_engine.cache_clear()
    get_session_factory.cache_clear()
    get_analytics_rw_engine.cache_clear()
