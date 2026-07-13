from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_admin, get_db
from app.api.schemas_abuse import AbuseLogOut, PaginatedAbuseLogs
from app.models import AbuseLog, Admin

router = APIRouter(prefix="/abuse-logs", tags=["abuse-logs"])


@router.get("", response_model=PaginatedAbuseLogs)
async def list_abuse_logs(
    telegram_id: int | None = Query(default=None),
    action: str | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=50, ge=1, le=200),
    session: AsyncSession = Depends(get_db),
    _: Admin = Depends(get_current_admin),
) -> PaginatedAbuseLogs:
    base = select(AbuseLog)
    if telegram_id:
        base = base.where(AbuseLog.telegram_id == telegram_id)
    if action:
        base = base.where(AbuseLog.action == action)
    count_q = select(func.count()).select_from(AbuseLog)
    if telegram_id:
        count_q = count_q.where(AbuseLog.telegram_id == telegram_id)
    if action:
        count_q = count_q.where(AbuseLog.action == action)
    total = int((await session.execute(count_q)).scalar() or 0)
    offset = (page - 1) * limit
    result = await session.execute(base.order_by(AbuseLog.created_at.desc()).offset(offset).limit(limit))
    items = list(result.scalars().all())
    return PaginatedAbuseLogs(items=items, total=total, page=page, limit=limit)
