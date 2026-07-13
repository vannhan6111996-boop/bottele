from __future__ import annotations

from typing import Any, Awaitable, Callable

from aiogram import BaseMiddleware
from aiogram.types import TelegramObject

from app.core.db import async_session
from app.services.bot_texts import get_bot_text_overrides, set_overrides_context


class BotTextsMiddleware(BaseMiddleware):
    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        async with async_session() as session:
            overrides = await get_bot_text_overrides(session)
        set_overrides_context(overrides)
        try:
            return await handler(event, data)
        finally:
            set_overrides_context(None)
