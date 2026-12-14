"""User, role, token-revocation, and audit-log repository."""

from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.auth import AuditLog, RevokedToken, Role, User, UserRole


def get_user_by_email(session: Session, email: str) -> User | None:
    """Fetch user by case-insensitive normalized email."""
    return session.scalar(select(User).where(User.email == email.strip().lower()))


def get_user_by_id(session: Session, user_id: UUID) -> User | None:
    """Fetch user by UUID primary key."""
    return session.scalar(select(User).where(User.id == user_id))


def get_user_roles(session: Session, user_id: UUID) -> list[str]:
    """Return sorted role names assigned to user_id."""
    stmt = (
        select(Role.name)
        .join(UserRole, UserRole.role_id == Role.id)
        .where(UserRole.user_id == user_id)
        .order_by(Role.name)
    )
    return list(session.scalars(stmt).all())


def list_users_paginated(
    session: Session,
    *,
    page: int,
    page_size: int,
) -> tuple[list[tuple[User, list[str]]], int]:
    """Return paginated users along with their assigned role names."""
    total = session.scalar(select(func.count(User.id))) or 0
    offset = (page - 1) * page_size
    users = list(
        session.scalars(
            select(User).order_by(User.created_at.desc()).offset(offset).limit(page_size)
        )
    )
    result = [(user, get_user_roles(session, user.id)) for user in users]
    return result, total


def ensure_roles_exist(session: Session, role_names: list[str]) -> list[Role]:
    """Resolve Role rows for role_names, raising ValueError if any role is missing."""
    roles = list(session.scalars(select(Role).where(Role.name.in_(role_names))))
    found = {role.name for role in roles}
    missing = [name for name in role_names if name not in found]
    if missing:
        raise ValueError(f"Unknown or unseeded roles: {missing}")
    return roles


def create_user(
    session: Session,
    *,
    email: str,
    full_name: str,
    password_hash: str,
    role_names: list[str],
    assigned_by: UUID | None = None,
) -> tuple[User, list[str]]:
    """Create a user and assign requested RBAC roles."""
    user = User(
        email=email.strip().lower(),
        full_name=full_name.strip(),
        password_hash=password_hash,
        is_active=True,
    )
    session.add(user)
    session.flush()

    roles = ensure_roles_exist(session, role_names)
    for role in roles:
        session.add(UserRole(user_id=user.id, role_id=role.id, assigned_by=assigned_by))
    session.flush()
    return user, sorted(role.name for role in roles)


def replace_user_roles(
    session: Session,
    *,
    user_id: UUID,
    role_names: list[str],
    assigned_by: UUID | None = None,
) -> list[str]:
    """Replace a user's RBAC roles atomically."""
    roles = ensure_roles_exist(session, role_names)
    existing_links = list(session.scalars(select(UserRole).where(UserRole.user_id == user_id)))
    for link in existing_links:
        session.delete(link)
    session.flush()

    for role in roles:
        session.add(UserRole(user_id=user_id, role_id=role.id, assigned_by=assigned_by))
    session.flush()
    return sorted(role.name for role in roles)


def is_token_revoked(session: Session, jti: str) -> bool:
    """Return True if token ID has been revoked."""
    row = session.scalar(select(RevokedToken.id).where(RevokedToken.jti == jti))
    return row is not None


def revoke_token(session: Session, *, jti: str, expires_at: datetime) -> None:
    """Persist token revocation idempotently."""
    if not is_token_revoked(session, jti):
        session.add(RevokedToken(jti=jti, expires_at=expires_at))
        session.flush()


def create_audit_log(
    session: Session,
    *,
    actor_user_id: UUID | None,
    action: str,
    resource_type: str,
    resource_id: str | None = None,
    ip_address: str | None = None,
    metadata: dict[str, Any] | None = None,
) -> AuditLog:
    """Insert an immutable audit log entry."""
    entry = AuditLog(
        actor_user_id=actor_user_id,
        action=action,
        resource_type=resource_type,
        resource_id=resource_id,
        ip_address=ip_address,
        metadata_json=metadata or {},
    )
    session.add(entry)
    session.flush()
    return entry


def list_audit_logs_paginated(
    session: Session,
    *,
    page: int,
    page_size: int,
    action: str | None = None,
) -> tuple[list[AuditLog], int]:
    """Return paginated audit log entries ordered newest first."""
    base_stmt = select(AuditLog)
    count_stmt = select(func.count(AuditLog.id))
    if action:
        base_stmt = base_stmt.where(AuditLog.action == action)
        count_stmt = count_stmt.where(AuditLog.action == action)

    total = session.scalar(count_stmt) or 0
    offset = (page - 1) * page_size
    rows = list(
        session.scalars(base_stmt.order_by(AuditLog.id.desc()).offset(offset).limit(page_size))
    )
    return rows, total
