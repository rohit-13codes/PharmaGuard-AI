"""Backend administration CLI (seed RBAC roles and bootstrap initial admin user)."""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

_BACKEND_DIR = Path(__file__).resolve().parents[1]
_REPO_ROOT = _BACKEND_DIR.parent
_DATABASE_DIR = _REPO_ROOT / "database"
for _p in (_BACKEND_DIR, _DATABASE_DIR):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from seeds.seed_roles import seed_roles  # noqa: E402

from app.core.security import hash_password  # noqa: E402
from app.models.auth import User  # noqa: E402
from app.repositories import user_repository  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint for backend DB bootstrapping."""
    parser = argparse.ArgumentParser(description="PharmaGuard AI Backend CLI")
    parser.add_argument(
        "--db-url",
        default=os.getenv("DATABASE_URL") or "sqlite:///./pharmaguard_dev.db",
    )
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("seed-roles", help="Ensure default RBAC roles exist")

    admin_cmd = sub.add_parser("bootstrap-admin", help="Create initial admin user if missing")
    admin_cmd.add_argument("--email", required=True)
    admin_cmd.add_argument("--full-name", default="Platform Administrator")
    admin_cmd.add_argument("--password", required=True)

    args = parser.parse_args(argv)
    engine = create_engine(args.db_url)
    with Session(engine) as session:
        if args.command == "seed-roles":
            created = seed_roles(session)
            session.commit()
            print(f"Seeded roles (created={created}).")
        elif args.command == "bootstrap-admin":
            seed_roles(session)
            existing = session.scalar(select(User).where(User.email == args.email.strip().lower()))
            if existing is not None:
                print(f"Admin user {existing.email} already exists.")
            else:
                user, roles = user_repository.create_user(
                    session,
                    email=args.email,
                    full_name=args.full_name,
                    password_hash=hash_password(args.password),
                    role_names=["admin"],
                )
                user_repository.create_audit_log(
                    session,
                    actor_user_id=user.id,
                    action="system.admin.bootstrapped",
                    resource_type="user",
                    resource_id=str(user.id),
                    metadata={"roles": roles},
                )
                session.commit()
                print(f"Created admin user {user.email} with roles {roles}.")
    engine.dispose()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
