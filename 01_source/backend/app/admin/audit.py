"""Centralized security and operational audit logging service."""

from typing import Any

from fastapi import Request
from sqlalchemy.orm import Session

from app.db.models import AuditLog, User


def extract_client_ip(request: Request | None) -> str | None:
    """Extract remote IP address safely without trusting arbitrary unvalidated chains."""
    if request is None or request.client is None:
        return None
    return request.client.host


def record_audit_event(
    db: Session,
    *,
    action: str,
    resource_type: str,
    status: str = "success",
    resource_id: str | None = None,
    user: User | None = None,
    user_email: str | None = None,
    user_role: str | None = None,
    details: dict[str, Any] | None = None,
    request: Request | None = None,
) -> AuditLog:
    """Persist an audit log record cleanly without logging secrets or raw payloads."""
    entry = AuditLog(
        user_id=user.id if user else None,
        user_email=user.email if user else user_email,
        user_role=user.role if user else user_role,
        action=action,
        resource_type=resource_type,
        resource_id=resource_id,
        status=status,
        details=details or {},
        ip_address=extract_client_ip(request),
    )
    db.add(entry)
    db.commit()
    db.refresh(entry)
    return entry
