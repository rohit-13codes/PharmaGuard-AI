"""Authentication, RBAC user management, and audit log schemas."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, Field

RoleName = Literal["admin", "researcher", "analyst", "viewer"]


class LoginRequest(BaseModel):
    """Email/password credentials for login."""

    email: str = Field(min_length=3, max_length=255)
    password: str = Field(min_length=8, max_length=256)


class UserOut(BaseModel):
    """Public user representation (never exposes password_hash)."""

    id: UUID
    email: str
    full_name: str
    is_active: bool
    roles: list[str]
    created_at: datetime


class TokenResponse(BaseModel):
    """Access token returned upon successful login."""

    access_token: str
    token_type: str = "bearer"
    expires_at: datetime
    user: UserOut


class UserCreateRequest(BaseModel):
    """Administrator user creation payload."""

    email: str = Field(min_length=3, max_length=255)
    full_name: str = Field(min_length=1, max_length=255)
    password: str = Field(min_length=8, max_length=256)
    roles: list[RoleName] = Field(min_length=1)


class UserUpdateRequest(BaseModel):
    """Administrator user role/status update payload."""

    full_name: str | None = Field(default=None, min_length=1, max_length=255)
    is_active: bool | None = None
    roles: list[RoleName] | None = None


class AuditLogOut(BaseModel):
    """Audit event output schema."""

    id: int
    actor_user_id: UUID | None
    action: str
    resource_type: str
    resource_id: str | None
    ip_address: str | None
    metadata: dict[str, Any]
    created_at: datetime
