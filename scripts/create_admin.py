"""Create or update an admin account (local or via docker on VPS)."""
from __future__ import annotations

import argparse
import asyncio
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from sqlalchemy import select

from app.core.db import async_session
from app.core.security import hash_password
from app.models import Admin
from app.services.admin_roles import VALID_ROLES, normalize_role


async def upsert_admin(username: str, password: str, role: str) -> None:
    role = normalize_role(role)
    if role not in VALID_ROLES:
        raise SystemExit(f"Invalid role: {role}. Use one of: {', '.join(sorted(VALID_ROLES))}")

    async with async_session() as session:
        result = await session.execute(select(Admin).where(Admin.username == username))
        admin = result.scalar_one_or_none()
        if admin:
            admin.password_hash = hash_password(password)
            admin.role = role
            action = "updated"
        else:
            session.add(Admin(username=username, password_hash=hash_password(password), role=role))
            action = "created"
        await session.commit()
    print(f"OK: admin {username!r} {action} with role={role}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Create or update admin account")
    parser.add_argument("username")
    parser.add_argument("password")
    parser.add_argument("--role", default="admin", help="owner | admin | viewer")
    args = parser.parse_args()
    asyncio.run(upsert_admin(args.username, args.password, args.role))


if __name__ == "__main__":
    main()
