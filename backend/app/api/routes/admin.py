"""Administrator user management and audit log endpoints (/api/v1/admin/*)."""

from __future__ import annotations

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy.orm import Session

from app.api.deps import AuthenticatedPrincipal, require_roles
from app.core.database import get_db_session
from app.repositories import user_repository
from app.schemas.auth import AuditLogOut, UserCreateRequest, UserOut, UserUpdateRequest
from app.schemas.common import PaginatedResponse
from app.services import auth_service

router = APIRouter(prefix="/api/v1/admin", tags=["admin"])
AdminPrincipal = Annotated[AuthenticatedPrincipal, Depends(require_roles("admin"))]


@router.get("/users", response_model=PaginatedResponse[UserOut])
def list_users(
    _admin: AdminPrincipal,
    session: Annotated[Session, Depends(get_db_session)],
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
) -> PaginatedResponse[UserOut]:
    """List users and their assigned RBAC roles."""
    rows, total = user_repository.list_users_paginated(session, page=page, page_size=page_size)
    items = [
        UserOut(
            id=user.id,
            email=user.email,
            full_name=user.full_name,
            is_active=user.is_active,
            roles=roles,
            created_at=user.created_at,
        )
        for user, roles in rows
    ]
    return PaginatedResponse(items=items, page=page, page_size=page_size, total=total)


@router.post("/users", response_model=UserOut, status_code=status.HTTP_201_CREATED)
def create_user(
    payload: UserCreateRequest,
    request: Request,
    admin: AdminPrincipal,
    session: Annotated[Session, Depends(get_db_session)],
) -> UserOut:
    """Create a user with Argon2id password hash and assigned roles."""
    client_ip = request.client.host if request.client else "unknown"
    return auth_service.create_managed_user(
        session,
        payload=payload,
        actor_user_id=admin.user.id,
        ip_address=client_ip,
    )


@router.patch("/users/{user_id}", response_model=UserOut)
def update_user(
    user_id: UUID,
    payload: UserUpdateRequest,
    request: Request,
    admin: AdminPrincipal,
    session: Annotated[Session, Depends(get_db_session)],
) -> UserOut:
    """Update user status, full name, or RBAC roles."""
    client_ip = request.client.host if request.client else "unknown"
    return auth_service.update_managed_user(
        session,
        target_user_id=user_id,
        payload=payload,
        actor_user_id=admin.user.id,
        ip_address=client_ip,
    )


@router.get("/audit-logs", response_model=PaginatedResponse[AuditLogOut])
def list_audit_logs(
    _admin: AdminPrincipal,
    session: Annotated[Session, Depends(get_db_session)],
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
    action: str | None = Query(default=None),
) -> PaginatedResponse[AuditLogOut]:
    """View security and administrative audit logs."""
    rows, total = user_repository.list_audit_logs_paginated(
        session,
        page=page,
        page_size=page_size,
        action=action,
    )
    items = [
        AuditLogOut(
            id=row.id,
            actor_user_id=row.actor_user_id,
            action=row.action,
            resource_type=row.resource_type,
            resource_id=row.resource_id,
            ip_address=row.ip_address,
            metadata=row.metadata_json,
            created_at=row.created_at,
        )
        for row in rows
    ]
    return PaginatedResponse(items=items, page=page, page_size=page_size, total=total)
