"""Authentication service handling registration, login verification, and audit logging."""

from fastapi import HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.admin.audit import record_audit_event
from app.auth.schemas import LoginRequest, RegisterRequest, TokenResponse, UserOut
from app.core.config import get_settings
from app.core.security import create_access_token, hash_password, verify_password
from app.db.models import User


def register_viewer_user(
    db: Session, payload: RegisterRequest, request: Request | None = None
) -> User:
    """Register a user; public sign-ups always receive the least-privileged viewer role."""
    normalized_email = payload.email.strip().lower()
    existing = db.scalar(select(User).where(User.email == normalized_email))
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        )

    user = User(
        email=normalized_email,
        full_name=payload.full_name.strip(),
        role="viewer",
        password_hash=hash_password(payload.password),
        is_active=True,
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    record_audit_event(
        db,
        action="auth.register",
        resource_type="user",
        resource_id=user.id,
        status="success",
        user=user,
        details={"role": user.role},
        request=request,
    )
    return user


def authenticate_user(
    db: Session, payload: LoginRequest, request: Request | None = None
) -> TokenResponse:
    """Validate credentials and issue a signed JWT access token."""
    settings = get_settings()
    normalized_email = payload.email.strip().lower()
    user = db.scalar(select(User).where(User.email == normalized_email))

    if not user or not verify_password(payload.password, user.password_hash):
        record_audit_event(
            db,
            action="auth.login_failed",
            resource_type="auth",
            status="denied",
            user_email=normalized_email,
            details={"reason": "invalid_credentials"},
            request=request,
        )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if not user.is_active:
        record_audit_event(
            db,
            action="auth.login_failed",
            resource_type="auth",
            resource_id=user.id,
            status="denied",
            user=user,
            details={"reason": "inactive_user"},
            request=request,
        )
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account is deactivated. Contact an administrator.",
        )

    token = create_access_token(subject=user.id, email=user.email, role=user.role)
    record_audit_event(
        db,
        action="auth.login",
        resource_type="auth",
        resource_id=user.id,
        status="success",
        user=user,
        details={"role": user.role},
        request=request,
    )
    return TokenResponse(
        access_token=token,
        expires_in_minutes=settings.jwt_access_token_expire_minutes,
        user=UserOut.model_validate(user),
    )
