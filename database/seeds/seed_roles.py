"""Idempotent RBAC role seeder for PharmaGuard AI."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.auth import Role

DEFAULT_ROLES: list[tuple[str, str]] = [
    ("admin", "Manage users, roles, configuration, pipelines, and audit logs."),
    (
        "researcher",
        "Search sources, inspect analytics, upload docs, and query AI assistant.",
    ),
    (
        "analyst",
        "Run approved analyses, inspect validated datasets, and export permitted summaries.",
    ),
    ("viewer", "Read-only access to authorized dashboards and reports."),
]


def seed_roles(session: Session) -> int:
    """Insert missing default RBAC roles and return number created."""
    created = 0
    for name, description in DEFAULT_ROLES:
        existing = session.scalar(select(Role).where(Role.name == name))
        if existing is None:
            session.add(Role(name=name, description=description))
            created += 1
    session.flush()
    return created
