from __future__ import annotations

import logging
from typing import Any, Awaitable, Callable

from aiogram import BaseMiddleware, Bot
from aiogram.types import CallbackQuery, Message, TelegramObject

from app.core.i18n import t
from app.services.antiflood import (
    extract_user_from_event,
    get_temp_ban_remaining,
    get_violation_level,
    handle_flood_violation,
    is_permanently_blocked,
    log_abuse,
    record_action_and_check_flood,
)
from app.core.db import async_session

logger = logging.getLogger(__name__)


class AntiFloodMiddleware(BaseMiddleware):
    """Rate limit + escalating bans: 30s -> 1m -> 3m -> 5m -> permanent."""

    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        telegram_id, username = extract_user_from_event(event)
        if not telegram_id:
            return await handler(event, data)

        bot: Bot | None = data.get("bot")

        if await is_permanently_blocked(telegram_id):
            async with async_session() as session:
                await log_abuse(
                    session,
                    telegram_id,
                    username,
                    action="blocked_attempt",
                    detail="User tried to interact while permanently banned",
                    violation_level=await get_violation_level(telegram_id),
                )
            if bot and isinstance(event, (Message, CallbackQuery)):
                await _notify_blocked(bot, event, telegram_id, permanent=True)
            return None

        remaining = await get_temp_ban_remaining(telegram_id)
        if remaining > 0:
            if bot and isinstance(event, (Message, CallbackQuery)):
                await _notify_blocked(bot, event, telegram_id, remaining=remaining)
            return None

        is_flood = await record_action_and_check_flood(telegram_id)
        if is_flood:
            action, ban_seconds = await handle_flood_violation(telegram_id, username)
            if bot and isinstance(event, (Message, CallbackQuery)):
                if action == "perm_ban":
                    await _notify_blocked(bot, event, telegram_id, permanent=True)
                elif ban_seconds:
                    await _notify_temp_ban(bot, event, telegram_id, ban_seconds)
            return None

        return await handler(event, data)


async def _get_lang(telegram_id: int) -> str:
    from sqlalchemy import select
    from app.models import User

    async with async_session() as session:
        result = await session.execute(select(User).where(User.telegram_id == telegram_id))
        user = result.scalar_one_or_none()
        return user.language if user else "vi"


async def _notify_temp_ban(bot: Bot, event: Message | CallbackQuery, telegram_id: int, seconds: int) -> None:
    lang = await _get_lang(telegram_id)
    text = t("flood_temp_ban", lang, seconds=seconds)
    chat_id = event.chat.id if isinstance(event, Message) else event.message.chat.id  # type: ignore[union-attr]
    try:
        await bot.send_message(chat_id, text, parse_mode="HTML")
    except Exception:
        pass


async def _notify_blocked(
    bot: Bot,
    event: Message | CallbackQuery,
    telegram_id: int,
    *,
    permanent: bool = False,
    remaining: int = 0,
) -> None:
    lang = await _get_lang(telegram_id)
    if permanent:
        text = t("flood_perm_ban", lang)
    else:
        text = t("flood_temp_ban", lang, seconds=remaining)
    chat_id = event.chat.id if isinstance(event, Message) else event.message.chat.id  # type: ignore[union-attr]
    try:
        await bot.send_message(chat_id, text, parse_mode="HTML")
    except Exception:
        pass
