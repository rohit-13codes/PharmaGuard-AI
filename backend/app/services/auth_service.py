"""Authentication, user provisioning, and audit logging service."""

from __future__ import annotations

from datetime import datetime
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.security import create_access_token, hash_password, verify_password
from app.models.auth import User
from app.repositories import user_repository
from app.schemas.auth import (
    TokenResponse,
    UserCreateRequest,
    UserOut,
    UserUpdateRequest,
)


def _to_user_out(user: User, roles: list[str]) -> UserOut:
    return UserOut(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        is_active=user.is_active,
        roles=roles,
        created_at=user.created_at,
    )


def login_user(
    session: Session,
    *,
    email: str,
    password: str,
    settings: Settings,
    ip_address: str | None = None,
) -> TokenResponse:
    """Authenticate email/password, issue JWT, and record audit log."""
    user = user_repository.get_user_by_email(session, email)
    if user is None or not verify_password(password, user.password_hash):
        user_repository.create_audit_log(
            session,
            actor_user_id=user.id if user else None,
            action="auth.login.failed",
            resource_type="user",
            resource_id=email.strip().lower(),
            ip_address=ip_address,
            metadata={"reason": "invalid_credentials"},
        )
        session.commit()
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )

    if not user.is_active:
        user_repository.create_audit_log(
            session,
            actor_user_id=user.id,
            action="auth.login.failed",
            resource_type="user",
            resource_id=str(user.id),
            ip_address=ip_address,
            metadata={"reason": "inactive_user"},
        )
        session.commit()
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User account is inactive.",
        )

    roles = user_repository.get_user_roles(session, user.id)
    token, _jti, expires_at = create_access_token(
        subject=str(user.id),
        roles=roles,
        settings=settings,
    )
    user_repository.create_audit_log(
        session,
        actor_user_id=user.id,
        action="auth.login.success",
        resource_type="user",
        resource_id=str(user.id),
        ip_address=ip_address,
        metadata={"roles": roles},
    )
    session.commit()
    return TokenResponse(
        access_token=token,
        expires_at=expires_at,
        user=_to_user_out(user, roles),
    )


def logout_user(
    session: Session,
    *,
    user_id: UUID,
    jti: str,
    expires_at: datetime,
    ip_address: str | None = None,
) -> None:
    """Revoke active access token and log logout."""
    user_repository.revoke_token(session, jti=jti, expires_at=expires_at)
    user_repository.create_audit_log(
        session,
        actor_user_id=user_id,
        action="auth.logout",
        resource_type="token",
        resource_id=jti,
        ip_address=ip_address,
    )
    session.commit()


def create_managed_user(
    session: Session,
    *,
    payload: UserCreateRequest,
    actor_user_id: UUID,
    ip_address: str | None = None,
) -> UserOut:
    """Admin-only user creation with Argon2id hashing and audit logging."""
    existing = user_repository.get_user_by_email(session, payload.email)
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A user with this email already exists.",
        )

    password_hash = hash_password(payload.password)
    try:
        user, roles = user_repository.create_user(
            session,
            email=payload.email,
            full_name=payload.full_name,
            password_hash=password_hash,
            role_names=list(payload.roles),
            assigned_by=actor_user_id,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc

    user_repository.create_audit_log(
        session,
        actor_user_id=actor_user_id,
        action="admin.user.created",
        resource_type="user",
        resource_id=str(user.id),
        ip_address=ip_address,
        metadata={"email": user.email, "roles": roles},
    )
    session.commit()
    session.refresh(user)
    return _to_user_out(user, roles)


def update_managed_user(
    session: Session,
    *,
    target_user_id: UUID,
    payload: UserUpdateRequest,
    actor_user_id: UUID,
    ip_address: str | None = None,
) -> UserOut:
    """Admin-only update of user name, active state, or roles."""
    user = user_repository.get_user_by_id(session, target_user_id)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found.",
        )

    changes: dict[str, object] = {}
    if payload.full_name is not None:
        user.full_name = payload.full_name.strip()
        changes["full_name"] = user.full_name
    if payload.is_active is not None:
        user.is_active = payload.is_active
        changes["is_active"] = user.is_active

    if payload.roles is not None:
        try:
            roles = user_repository.replace_user_roles(
                session,
                user_id=user.id,
                role_names=list(payload.roles),
                assigned_by=actor_user_id,
            )
            changes["roles"] = roles
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=str(exc),
            ) from exc
    else:
        roles = user_repository.get_user_roles(session, user.id)

    user_repository.create_audit_log(
        session,
        actor_user_id=actor_user_id,
        action="admin.user.updated",
        resource_type="user",
        resource_id=str(user.id),
        ip_address=ip_address,
        metadata=changes,
    )
    session.commit()
    session.refresh(user)
    return _to_user_out(user, roles)
