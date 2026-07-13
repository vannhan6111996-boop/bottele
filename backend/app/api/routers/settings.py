from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_admin, get_db
from app.api.schemas import BotTextsOut, BotTextsUpdate, RuntimeConfigOut, SettingsUpdate
from app.core.config import settings as env_settings
from app.models import Admin
from app.services.audit import log_admin_action
from app.services.realtime import publish_invalidate
from app.services.bot_texts import (
    BOT_TEXT_GROUPS,
    catalog_for_api,
    get_bot_text_overrides,
    invalidate_bot_texts_cache,
    save_bot_text_overrides,
)
from app.services.settings_service import get_all_settings, invalidate_antiflood_cache, set_setting

router = APIRouter(prefix="/settings", tags=["settings"])


@router.get("")
async def get_settings(
    session: AsyncSession = Depends(get_db),
    _: Admin = Depends(get_current_admin),
) -> dict[str, str]:
    return await get_all_settings(session)


@router.get("/runtime", response_model=RuntimeConfigOut)
async def get_runtime_config(_: Admin = Depends(get_current_admin)) -> RuntimeConfigOut:
    return RuntimeConfigOut(
        bank_account=env_settings.bank_account,
        bank_code=env_settings.bank_code,
        bank_account_name=env_settings.bank_account_name,
        sepay_configured=bool(env_settings.sepay_api_key),
        order_code_prefix=env_settings.order_code_prefix,
    )


@router.get("/bot-texts", response_model=BotTextsOut)
async def get_bot_texts(
    session: AsyncSession = Depends(get_db),
    _: Admin = Depends(get_current_admin),
) -> BotTextsOut:
    overrides = await get_bot_text_overrides(session)
    return BotTextsOut(
        groups=[{"id": gid, "label": label} for gid, label in BOT_TEXT_GROUPS],
        items=catalog_for_api(overrides),
    )


@router.put("/bot-texts", response_model=BotTextsOut)
async def update_bot_texts(
    body: BotTextsUpdate,
    session: AsyncSession = Depends(get_db),
    admin: Admin = Depends(get_current_admin),
) -> BotTextsOut:
    await save_bot_text_overrides(session, body.overrides)
    await invalidate_bot_texts_cache()
    await log_admin_action(session, admin.username, "settings.bot_texts", "update", commit=True)
    await publish_invalidate("settings")
    overrides = await get_bot_text_overrides(session)
    return BotTextsOut(
        groups=[{"id": gid, "label": label} for gid, label in BOT_TEXT_GROUPS],
        items=catalog_for_api(overrides),
    )


@router.put("")
async def update_settings(
    body: SettingsUpdate,
    session: AsyncSession = Depends(get_db),
    admin: Admin = Depends(get_current_admin),
) -> dict[str, str]:
    for key, value in body.settings.items():
        await set_setting(session, key, str(value))
    await invalidate_antiflood_cache()
    await log_admin_action(session, admin.username, "settings.update", ",".join(body.settings.keys()), commit=True)
    await publish_invalidate("settings")
    return await get_all_settings(session)
