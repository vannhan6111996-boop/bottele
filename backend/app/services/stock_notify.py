from __future__ import annotations

import asyncio
import logging

from aiogram import Bot
from app.bot.defaults import BOT_DEFAULTS
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.db import async_session
from app.core.i18n import format_price, t
from app.core.redis_client import get_redis
from app.models import Product, User
from app.services.exchange_rate import format_usdt_price, vnd_to_usdt_amount
from app.services.inventory import get_stock_count
from app.services.usdt_pricing import get_usdt_pricing_context

logger = logging.getLogger(__name__)


def _notify_price_label(
    amount: int,
    *,
    lang: str,
    usdt_enabled: bool,
    usdt_rate: int,
    usdt_discount: int,
) -> str:
    if lang == "en" and usdt_enabled and usdt_rate > 0:
        usdt = vnd_to_usdt_amount(amount, usdt_rate, discount_percent=usdt_discount)
        return format_usdt_price(usdt, lang)
    if lang == "vi" and usdt_enabled and usdt_rate > 0:
        usdt = vnd_to_usdt_amount(amount, usdt_rate, discount_percent=usdt_discount)
        return f"<b>{format_price(amount)}</b> · ⚡ <b>{format_usdt_price(usdt, lang)}</b>"
    return f"<b>{format_price(amount)}</b>"


async def notify_users_restock(product_id: int, added_count: int) -> None:
    if added_count <= 0:
        return
    try:
        redis = await get_redis()
        throttle_key = f"restock_notify:{product_id}"
        if not await redis.set(throttle_key, "1", nx=True, ex=3600):
            return
    except Exception as exc:
        logger.warning("Restock throttle skipped: %s", exc)

    async with async_session() as session:
        result = await session.execute(select(Product).where(Product.id == product_id, Product.is_active.is_(True)))
        product = result.scalar_one_or_none()
        if not product:
            return
        stock = await get_stock_count(session, product_id)
        if stock <= 0:
            return
        product_name = product.name
        product_price = product.price
        usdt_ctx = await get_usdt_pricing_context(session)
        users_result = await session.execute(select(User).where(User.is_blocked.is_(False)))
        users = list(users_result.scalars().all())

    bot = Bot(token=settings.bot_token, default=BOT_DEFAULTS)
    try:
        for user in users:
            lang = user.language or "vi"
            price = _notify_price_label(
                product_price,
                lang=lang,
                usdt_enabled=usdt_ctx["enabled"],
                usdt_rate=usdt_ctx["rate"],
                usdt_discount=usdt_ctx["discount_percent"],
            )
            text = t(
                "stock_restock",
                lang,
                product=product_name,
                price=price,
                added=added_count,
                stock=stock,
            )
            keyboard = InlineKeyboardMarkup(
                inline_keyboard=[
                    [
                        InlineKeyboardButton(
                            text=t("buy_now", lang),
                            callback_data=f"product:{product.id}",
                        )
                    ]
                ]
            )
            try:
                await bot.send_message(user.telegram_id, text, parse_mode="HTML", reply_markup=keyboard)
                await asyncio.sleep(0.05)
            except Exception:
                continue
    finally:
        await bot.session.close()

    logger.info("Restock notify sent for product %s (%s users)", product_id, len(users))


def schedule_restock_notify(product_id: int, added_count: int) -> None:
    asyncio.create_task(notify_users_restock(product_id, added_count))
