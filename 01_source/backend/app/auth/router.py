"""Authentication API routes (/api/v1/auth/*)."""

from fastapi import APIRouter, Depends, Request, status
from sqlalchemy.orm import Session

from app.auth.dependencies import get_current_user
from app.auth.schemas import LoginRequest, RegisterRequest, TokenResponse, UserOut
from app.auth.service import authenticate_user, register_viewer_user
from app.core.config import get_settings
from app.core.rate_limit import client_rate_key, rate_limiter
from app.db.models import User
from app.db.session import get_db

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/register", response_model=UserOut, status_code=status.HTTP_201_CREATED)
def register(
    payload: RegisterRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> User:
    """Register a new viewer account."""
    settings = get_settings()
    rate_limiter.check(
        client_rate_key(request, "auth_register"), settings.auth_rate_limit_per_minute
    )
    return register_viewer_user(db, payload, request=request)


@router.post("/login", response_model=TokenResponse)
def login(
    payload: LoginRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> TokenResponse:
    """Authenticate email/password and return a JWT bearer token."""
    settings = get_settings()
    rate_limiter.check(
        client_rate_key(request, "auth_login"), settings.auth_rate_limit_per_minute
    )
    return authenticate_user(db, payload, request=request)


@router.get("/me", response_model=UserOut)
def get_me(current_user: User = Depends(get_current_user)) -> User:
    """Return the authenticated user's profile."""
    return current_user
