from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_admin, get_db
from app.api.schemas import StatsOut
from app.models import Admin
from app.services.stats import get_dashboard_stats

router = APIRouter(prefix="/stats", tags=["stats"])


@router.get("", response_model=StatsOut)
async def stats(
    session: AsyncSession = Depends(get_db),
    _: Admin = Depends(get_current_admin),
) -> StatsOut:
    data = await get_dashboard_stats(session)
    return StatsOut(**data)
