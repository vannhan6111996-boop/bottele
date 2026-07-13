from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_admin, get_db
from app.api.schemas import SystemResourcesOut
from app.models import Admin
from app.services.exchange_rate import get_usdt_vnd_rate
from app.services.system_metrics import collect_system_metrics
from app.services.usdt_pricing import get_manual_usdt_rate, get_usdt_discount_percent, is_usdt_display_enabled

router = APIRouter(prefix="/system", tags=["system"])


@router.get("/resources", response_model=SystemResourcesOut)
async def system_resources(_: Admin = Depends(get_current_admin)) -> SystemResourcesOut:
    data = await collect_system_metrics()
    return SystemResourcesOut(**data)


@router.get("/usdt-rate")
async def usdt_rate(
    session: AsyncSession = Depends(get_db),
    _: Admin = Depends(get_current_admin),
) -> dict:
    manual = await get_manual_usdt_rate(session)
    rate = await get_usdt_vnd_rate(manual_rate=manual)
    return {
        "rate": rate,
        "discount_percent": await get_usdt_discount_percent(session),
        "display_enabled": await is_usdt_display_enabled(session),
        "manual_rate": manual,
    }
