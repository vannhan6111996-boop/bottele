from __future__ import annotations

import logging
import time
import uuid
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import async_session
from app.core.redis_client import get_redis
from app.models import AbuseLog, User
from app.services.realtime import publish_invalidate
from app.services.settings_service import get_antiflood_config

logger = logging.getLogger(__name__)


def _ban_duration_for_level(level: int, ladder: tuple[int, int, int, int]) -> int | None:
    """level 1-4 -> temp ban seconds, 5+ -> permanent (None)."""
    if level <= 0:
        return ladder[0]
    if level <= len(ladder):
        return ladder[level - 1]
    return None


async def log_abuse(
    session: AsyncSession,
    telegram_id: int,
    username: str | None,
    action: str,
    detail: str,
    violation_level: int = 0,
    ban_seconds: int | None = None,
) -> None:
    session.add(
        AbuseLog(
            telegram_id=telegram_id,
            username=username,
            action=action,
            detail=detail,
            violation_level=violation_level,
            ban_seconds=ban_seconds,
        )
    )
    await session.commit()
    await publish_invalidate("abuse_logs")
    logger.warning(
        "abuse telegram_id=%s action=%s level=%s detail=%s",
        telegram_id,
        action,
        violation_level,
        detail,
    )


async def is_permanently_blocked(telegram_id: int) -> bool:
    redis = await get_redis()
    cached = await redis.get(f"blocked:perm:{telegram_id}")
    if cached == "1":
        return True
    async with async_session() as session:
        result = await session.execute(select(User).where(User.telegram_id == telegram_id))
        user = result.scalar_one_or_none()
        if user and user.is_blocked:
            await redis.setex(f"blocked:perm:{telegram_id}", 300, "1")
            return True
    return False


async def get_temp_ban_remaining(telegram_id: int) -> int:
    redis = await get_redis()
    ttl = await redis.ttl(f"blocked:temp:{telegram_id}")
    return max(0, int(ttl)) if ttl and ttl > 0 else 0


async def record_action_and_check_flood(telegram_id: int) -> bool:
    """Returns True if user is flooding (threshold exceeded)."""
    cfg = await get_antiflood_config()
    redis = await get_redis()
    key = f"flood:events:{telegram_id}"
    now = time.time()
    window = cfg.window_seconds
    pipe = redis.pipeline()
    pipe.zadd(key, {f"{now}:{uuid.uuid4().hex[:8]}": now})
    pipe.zremrangebyscore(key, 0, now - window)
    pipe.zcard(key)
    pipe.expire(key, max(window * 2, 60))
    results = await pipe.execute()
    count = int(results[2])
    return count > cfg.max_events


async def get_violation_level(telegram_id: int) -> int:
    redis = await get_redis()
    val = await redis.get(f"flood:violations:{telegram_id}")
    return int(val) if val else 0


async def increment_violation(telegram_id: int) -> int:
    cfg = await get_antiflood_config()
    redis = await get_redis()
    key = f"flood:violations:{telegram_id}"
    level = await redis.incr(key)
    reset_sec = cfg.violation_reset_hours * 3600
    await redis.expire(key, reset_sec)
    return int(level)


async def apply_temp_ban(telegram_id: int, seconds: int) -> None:
    redis = await get_redis()
    await redis.setex(f"blocked:temp:{telegram_id}", seconds, "1")


async def apply_permanent_ban(telegram_id: int, username: str | None) -> None:
    redis = await get_redis()
    await redis.set(f"blocked:perm:{telegram_id}", "1")
    async with async_session() as session:
        result = await session.execute(select(User).where(User.telegram_id == telegram_id))
        user = result.scalar_one_or_none()
        if user:
            user.is_blocked = True
        else:
            session.add(User(telegram_id=telegram_id, username=username, is_blocked=True))
        await log_abuse(
            session,
            telegram_id,
            username,
            action="perm_ban",
            detail="Permanent ban after repeated flood violations",
            violation_level=5,
            ban_seconds=None,
        )


async def handle_flood_violation(
    telegram_id: int,
    username: str | None,
) -> tuple[str, int | None]:
    """
    Escalate ban. Returns (action_type, ban_seconds or None if permanent).
    """
    cfg = await get_antiflood_config()
    level = await increment_violation(telegram_id)
    ban_seconds = _ban_duration_for_level(level, cfg.ban_ladder)

    async with async_session() as session:
        if ban_seconds is None:
            await apply_permanent_ban(telegram_id, username)
            return "perm_ban", None

        await apply_temp_ban(telegram_id, ban_seconds)
        await log_abuse(
            session,
            telegram_id,
            username,
            action="temp_ban",
            detail=f"Flood detected — temp ban {ban_seconds}s (violation #{level})",
            violation_level=level,
            ban_seconds=ban_seconds,
        )
        return "temp_ban", ban_seconds


def extract_user_from_event(event: Any) -> tuple[int | None, str | None]:
    user = getattr(event, "from_user", None)
    if user:
        return user.id, user.username
    return None, None
