from __future__ import annotations

import json
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings as env_settings
from app.core.redis_client import get_redis
from app.models import Setting

CACHE_KEY = "config:antiflood"
CACHE_TTL = 60

DEFAULT_SETTINGS: dict[str, str] = {
    "support_content": "Liên hệ admin qua Telegram để được hỗ trợ.",
    "admin_telegram": "",
    "welcome_extra": "",
    "bot_text_overrides": "{}",
    "shop_display_name": "Catt Shop",
    "order_expire_minutes": str(env_settings.order_expire_minutes),
    "products_per_page": str(env_settings.products_per_page),
    "flood_max_events": str(env_settings.flood_max_events),
    "flood_window_seconds": str(env_settings.flood_window_seconds),
    "flood_ban_30s": str(env_settings.flood_ban_30s),
    "flood_ban_1m": str(env_settings.flood_ban_1m),
    "flood_ban_3m": str(env_settings.flood_ban_3m),
    "flood_ban_5m": str(env_settings.flood_ban_5m),
    "flood_violation_reset_hours": str(env_settings.flood_violation_reset_hours),
    "usdt_display_enabled": "true",
    "usdt_discount_percent": "10",
    "usdt_vnd_rate_manual": "",
}


@dataclass(frozen=True)
class AntifloodConfig:
    max_events: int
    window_seconds: int
    ban_ladder: tuple[int, int, int, int]
    violation_reset_hours: int


def _parse_int(value: str, default: int) -> int:
    try:
        return max(1, int(value))
    except (TypeError, ValueError):
        return default


async def _load_antiflood_from_db(session: AsyncSession) -> AntifloodConfig:
    keys = [
        "flood_max_events",
        "flood_window_seconds",
        "flood_ban_30s",
        "flood_ban_1m",
        "flood_ban_3m",
        "flood_ban_5m",
        "flood_violation_reset_hours",
    ]
    result = await session.execute(select(Setting).where(Setting.key.in_(keys)))
    stored = {row.key: row.value for row in result.scalars().all()}

    def val(key: str) -> str:
        return stored.get(key) or DEFAULT_SETTINGS[key]

    return AntifloodConfig(
        max_events=_parse_int(val("flood_max_events"), env_settings.flood_max_events),
        window_seconds=_parse_int(val("flood_window_seconds"), env_settings.flood_window_seconds),
        ban_ladder=(
            _parse_int(val("flood_ban_30s"), env_settings.flood_ban_30s),
            _parse_int(val("flood_ban_1m"), env_settings.flood_ban_1m),
            _parse_int(val("flood_ban_3m"), env_settings.flood_ban_3m),
            _parse_int(val("flood_ban_5m"), env_settings.flood_ban_5m),
        ),
        violation_reset_hours=_parse_int(
            val("flood_violation_reset_hours"), env_settings.flood_violation_reset_hours
        ),
    )


async def get_antiflood_config(session: AsyncSession | None = None) -> AntifloodConfig:
    redis = await get_redis()
    cached = await redis.get(CACHE_KEY)
    if cached:
        data = json.loads(cached)
        return AntifloodConfig(
            max_events=data["max_events"],
            window_seconds=data["window_seconds"],
            ban_ladder=tuple(data["ban_ladder"]),
            violation_reset_hours=data["violation_reset_hours"],
        )

    if session is None:
        from app.core.db import async_session

        async with async_session() as session:
            cfg = await _load_antiflood_from_db(session)
    else:
        cfg = await _load_antiflood_from_db(session)

    await redis.setex(
        CACHE_KEY,
        CACHE_TTL,
        json.dumps(
            {
                "max_events": cfg.max_events,
                "window_seconds": cfg.window_seconds,
                "ban_ladder": list(cfg.ban_ladder),
                "violation_reset_hours": cfg.violation_reset_hours,
            }
        ),
    )
    return cfg


async def invalidate_antiflood_cache() -> None:
    redis = await get_redis()
    await redis.delete(CACHE_KEY)


async def get_setting(session: AsyncSession, key: str, default: str = "") -> str:
    result = await session.execute(select(Setting).where(Setting.key == key))
    row = result.scalar_one_or_none()
    if row:
        return row.value
    return DEFAULT_SETTINGS.get(key, default)


async def set_setting(session: AsyncSession, key: str, value: str) -> None:
    stmt = pg_insert(Setting).values(key=key, value=value)
    stmt = stmt.on_conflict_do_update(
        index_elements=[Setting.key],
        set_={"value": value},
    )
    await session.execute(stmt)
    await session.commit()


async def get_all_settings(session: AsyncSession) -> dict[str, str]:
    result = await session.execute(select(Setting))
    data = {row.key: row.value for row in result.scalars().all()}
    for k, v in DEFAULT_SETTINGS.items():
        data.setdefault(k, v)
    return data


def get_int_setting(cfg: dict[str, str], key: str, env_default: int) -> int:
    try:
        return max(1, int(cfg.get(key) or env_default))
    except (TypeError, ValueError):
        return env_default


async def get_order_expire_minutes(session: AsyncSession) -> int:
    cfg = await get_all_settings(session)
    return get_int_setting(cfg, "order_expire_minutes", env_settings.order_expire_minutes)


async def get_products_per_page(session: AsyncSession) -> int:
    cfg = await get_all_settings(session)
    return get_int_setting(cfg, "products_per_page", env_settings.products_per_page)


async def get_shop_display_name(session: AsyncSession) -> str:
    name = (await get_setting(session, "shop_display_name", "Catt Shop")).strip()
    return name or "Catt Shop"
