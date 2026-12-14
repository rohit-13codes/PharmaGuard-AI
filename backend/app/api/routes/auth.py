"""Authentication endpoints (/api/v1/auth/*)."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy.orm import Session

from app.api.deps import AuthenticatedPrincipal, get_current_principal
from app.core.config import Settings, get_settings
from app.core.database import get_db_session
from app.core.security import SlidingWindowRateLimiter
from app.schemas.auth import LoginRequest, TokenResponse, UserOut
from app.services import auth_service

router = APIRouter(prefix="/api/v1/auth", tags=["auth"])
_LOGIN_LIMITER = SlidingWindowRateLimiter(max_requests=20, window_seconds=60)


def get_login_rate_limiter() -> SlidingWindowRateLimiter:
    """Dependency returning the login rate limiter (overridable in tests)."""
    return _LOGIN_LIMITER


@router.post("/login", response_model=TokenResponse)
def login(
    payload: LoginRequest,
    request: Request,
    session: Annotated[Session, Depends(get_db_session)],
    settings: Annotated[Settings, Depends(get_settings)],
    limiter: Annotated[SlidingWindowRateLimiter, Depends(get_login_rate_limiter)],
) -> TokenResponse:
    """Authenticate credentials and issue an access token."""
    client_ip = request.client.host if request.client else "unknown"
    if not limiter.allow(client_ip):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many login attempts. Please wait and try again.",
        )
    return auth_service.login_user(
        session,
        email=payload.email,
        password=payload.password,
        settings=settings,
        ip_address=client_ip,
    )


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(
    request: Request,
    principal: Annotated[AuthenticatedPrincipal, Depends(get_current_principal)],
    session: Annotated[Session, Depends(get_db_session)],
) -> Response:
    """Revoke current access token and record logout audit event."""
    client_ip = request.client.host if request.client else "unknown"
    auth_service.logout_user(
        session,
        user_id=principal.user.id,
        jti=principal.token_jti,
        expires_at=principal.token_expires_at,
        ip_address=client_ip,
    )
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/me", response_model=UserOut)
def get_me(
    principal: Annotated[AuthenticatedPrincipal, Depends(get_current_principal)],
) -> UserOut:
    """Return current authenticated user profile and roles."""
    user = principal.user
    return UserOut(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        is_active=user.is_active,
        roles=principal.roles,
        created_at=user.created_at,
    )
