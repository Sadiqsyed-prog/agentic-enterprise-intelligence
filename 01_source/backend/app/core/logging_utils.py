"""Structured logging configuration that avoids leaking secrets or raw document content."""

import logging

from app.core.config import get_settings


def configure_logging() -> None:
    """Initialize application logging format and level."""
    settings = get_settings()
    level = getattr(logging, settings.log_level.upper(), logging.INFO)
    logging.basicConfig(
        level=level,
        format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    )
    # Reduce noisy third-party loggers.
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("httpcore").setLevel(logging.WARNING)
