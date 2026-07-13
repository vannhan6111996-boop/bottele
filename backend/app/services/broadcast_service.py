from __future__ import annotations

import asyncio
import json
import os

from aiogram import Bot
from aiogram.types import FSInputFile, InputMediaPhoto
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Broadcast, BroadcastStatus, User
from app.services.realtime import publish_invalidate

MEDIA_GROUP_LIMIT = 10


def parse_media_paths(broadcast: Broadcast) -> list[str]:
    raw = getattr(broadcast, "media_paths", None) or "[]"
    try:
        paths = json.loads(raw) if isinstance(raw, str) else list(raw or [])
    except (TypeError, json.JSONDecodeError):
        return []
    return [p for p in paths if isinstance(p, str) and os.path.isfile(p)]


def _cleanup_media_files(paths: list[str]) -> None:
    for path in paths:
        try:
            if os.path.isfile(path):
                os.remove(path)
        except OSError:
            continue


async def _send_to_user(
    bot: Bot,
    telegram_id: int,
    message: str,
    media_paths: list[str],
) -> None:
    text = (message or "").strip()
    if not media_paths:
        if text:
            await bot.send_message(telegram_id, text, parse_mode="HTML")
        return

    remaining = list(media_paths)
    first_batch = True
    while remaining:
        batch = remaining[:MEDIA_GROUP_LIMIT]
        remaining = remaining[MEDIA_GROUP_LIMIT:]

        if len(batch) == 1 and first_batch:
            caption = text or None
            await bot.send_photo(
                telegram_id,
                FSInputFile(batch[0]),
                caption=caption,
                parse_mode="HTML" if caption else None,
            )
        else:
            media: list[InputMediaPhoto] = []
            for i, path in enumerate(batch):
                caption = text if first_batch and i == 0 and text else None
                media.append(
                    InputMediaPhoto(
                        media=FSInputFile(path),
                        caption=caption,
                        parse_mode="HTML" if caption else None,
                    )
                )
            await bot.send_media_group(telegram_id, media)
        first_batch = False


async def send_broadcast(session: AsyncSession, bot: Bot, broadcast_id: int) -> int:
    result = await session.execute(select(Broadcast).where(Broadcast.id == broadcast_id))
    broadcast = result.scalar_one_or_none()
    if not broadcast:
        return 0

    media_paths = parse_media_paths(broadcast)
    message = broadcast.message or ""

    broadcast.status = BroadcastStatus.sending
    await session.commit()
    await publish_invalidate("broadcast")

    users_result = await session.execute(select(User).where(User.is_blocked.is_(False)))
    users = list(users_result.scalars().all())

    sent = 0
    for user in users:
        try:
            await _send_to_user(bot, user.telegram_id, message, media_paths)
            sent += 1
            await asyncio.sleep(0.05)
        except Exception:
            continue

    broadcast.sent_count = sent
    broadcast.status = BroadcastStatus.completed
    broadcast.media_paths = "[]"
    await session.commit()
    await publish_invalidate("broadcast")
    _cleanup_media_files(media_paths)
    return sent
