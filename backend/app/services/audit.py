from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncSession

from app.models import AdminAuditLog


async def log_admin_action(
    session: AsyncSession,
    admin_username: str,
    action: str,
    detail: str = "",
    *,
    commit: bool = True,
) -> None:
    session.add(
        AdminAuditLog(
            admin_username=admin_username,
            action=action,
            detail=detail[:4000],
        )
    )
    if commit:
        await session.commit()
