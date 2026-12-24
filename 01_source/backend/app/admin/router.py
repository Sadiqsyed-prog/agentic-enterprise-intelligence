"""Admin routes for audit trail inspection and user RBAC management."""

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.admin.audit import record_audit_event
from app.admin.schemas import (
    AuditLogOut,
    RuntimeLLMUpdateRequest,
    RuntimeLLMUpdateResponse,
    UserRoleUpdateRequest,
)
from app.auth.dependencies import require_roles
from app.auth.schemas import UserOut
from app.core.config import get_effective_llm_config, set_runtime_llm_override
from app.db.models import AuditLog, User
from app.db.session import get_db

router = APIRouter(prefix="/admin", tags=["admin"])


@router.get("/audit-logs", response_model=list[AuditLogOut])
def list_audit_logs(
    limit: int = Query(default=100, ge=1, le=500),
    action: str | None = Query(default=None),
    _admin: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
) -> list[AuditLog]:
    """Return recent security & action audit trail entries (Admin only)."""
    stmt = select(AuditLog).order_by(AuditLog.created_at.desc(), AuditLog.id.desc()).limit(limit)
    if action:
        stmt = stmt.where(AuditLog.action == action)
    return list(db.scalars(stmt).all())


@router.get("/users", response_model=list[UserOut])
def list_users(
    _admin: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
) -> list[User]:
    """List registered platform users (Admin only)."""
    return list(db.scalars(select(User).order_by(User.created_at.asc())).all())


@router.patch("/users/{user_id}/role", response_model=UserOut)
def update_user_role(
    user_id: str,
    payload: UserRoleUpdateRequest,
    request: Request,
    admin: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
) -> User:
    """Update a user's RBAC role or active status (Admin only)."""
    target = db.get(User, user_id)
    if not target:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    if target.id == admin.id and payload.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Admins cannot demote their own active administrator role.",
        )

    previous_role = target.role
    target.role = payload.role
    if payload.is_active is not None:
        if target.id == admin.id and not payload.is_active:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Admins cannot deactivate their own account.",
            )
        target.is_active = payload.is_active

    db.commit()
    db.refresh(target)

    record_audit_event(
        db,
        action="admin.role_change",
        resource_type="user",
        resource_id=target.id,
        status="success",
        user=admin,
        details={
            "target_email": target.email,
            "previous_role": previous_role,
            "new_role": target.role,
            "is_active": target.is_active,
        },
        request=request,
    )
    return target


@router.patch("/llm-provider", response_model=RuntimeLLMUpdateResponse)
def switch_runtime_llm_provider(
    payload: RuntimeLLMUpdateRequest,
    request: Request,
    admin: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
) -> RuntimeLLMUpdateResponse:
    """Switch active LLM provider among safe configured presets (Admin only, audited)."""
    set_runtime_llm_override(payload.provider, model=payload.model)
    active_provider, active_model = get_effective_llm_config()
    record_audit_event(
        db,
        action="admin.llm_provider_change",
        resource_type="runtime_config",
        status="success",
        user=admin,
        details={"provider": active_provider, "model": active_model},
        request=request,
    )
    return RuntimeLLMUpdateResponse(llm_provider=active_provider, llm_model=active_model)
