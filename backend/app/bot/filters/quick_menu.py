from __future__ import annotations

from aiogram.filters import BaseFilter
from aiogram.types import Message

from app.core.db import async_session
from app.services.bot_texts import resolve_quick_menu_key


class QuickMenuFilter(BaseFilter):
    async def __call__(self, message: Message) -> bool | dict[str, str]:
        if not message.text:
            return False
        async with async_session() as session:
            key = await resolve_quick_menu_key(session, message.text)
        if key:
            return {"quick_menu_key": key}
        return False
