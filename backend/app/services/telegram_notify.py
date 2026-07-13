from __future__ import annotations

from aiogram import Bot
from app.bot.defaults import BOT_DEFAULTS

from app.core.config import settings


async def send_telegram_message(telegram_id: int, text: str) -> None:
    bot = Bot(token=settings.bot_token, default=BOT_DEFAULTS)
    try:
        await bot.send_message(telegram_id, text, parse_mode="HTML")
    finally:
        await bot.session.close()
