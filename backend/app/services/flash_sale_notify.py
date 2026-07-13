from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass
from datetime import datetime, timezone

from aiogram import Bot
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup
from sqlalchemy import select

from app.bot.defaults import BOT_DEFAULTS
from app.core.config import settings
from app.core.db import async_session
from app.core.i18n import format_price, t
from app.core.redis_client import get_redis
from app.models import Product, User
from app.services.flash_sale import format_flash_slots_line

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class FlashSaleSnapshot:
    sale_price: int | None
    sale_starts_at: datetime | None
    sale_ends_at: datetime | None
    sale_quantity_limit: int | None
    price: int


def has_flash_sale_config(product: Product) -> bool:
    sale = product.sale_price
    return sale is not None and sale > 0 and sale < product.price


def flash_sale_config_changed(before: FlashSaleSnapshot, after: Product) -> bool:
    if not has_flash_sale_config(after) or not after.is_active:
        return False
    return (
        before.sale_price != after.sale_price
        or before.sale_starts_at != after.sale_starts_at
        or         before.sale_ends_at != after.sale_ends_at
        or before.sale_quantity_limit != after.sale_quantity_limit
        or before.price != after.price
    )


def snapshot_product(product: Product) -> FlashSaleSnapshot:
    return FlashSaleSnapshot(
        sale_price=product.sale_price,
        sale_starts_at=product.sale_starts_at,
        sale_ends_at=product.sale_ends_at,
        sale_quantity_limit=product.sale_quantity_limit,
        price=product.price,
    )


def _fmt_dt(dt: datetime | None, lang: str) -> str:
    if not dt:
        return ""
    local = dt.astimezone() if dt.tzinfo else dt.replace(tzinfo=timezone.utc).astimezone()
    if lang == "en":
        return local.strftime("%d/%m/%Y %H:%M")
    return local.strftime("%d/%m/%Y %H:%M")


def _schedule_text(product: Product, lang: str) -> str:
    now = datetime.now(timezone.utc)
    parts: list[str] = []
    if product.sale_starts_at and product.sale_starts_at > now:
        parts.append(t("flash_sale_starts", lang, dt=_fmt_dt(product.sale_starts_at, lang)))
    if product.sale_ends_at:
        parts.append(t("flash_sale_ends", lang, dt=_fmt_dt(product.sale_ends_at, lang)))
    if not parts:
        return ""
    return t("flash_sale_schedule", lang, schedule="\n".join(parts))


async def notify_users_flash_sale(product_id: int) -> None:
    async with async_session() as session:
        result = await session.execute(
            select(Product).where(Product.id == product_id, Product.is_active.is_(True))
        )
        product = result.scalar_one_or_none()
        if not product or not has_flash_sale_config(product):
            return

        throttle_key = f"flash_sale_notify:{product_id}:{product.sale_price}"
        try:
            redis = await get_redis()
            if not await redis.set(throttle_key, "1", nx=True, ex=1800):
                logger.info("Flash sale notify throttled for product %s", product_id)
                return
        except Exception as exc:
            logger.warning("Flash sale throttle skipped: %s", exc)

        users_result = await session.execute(select(User).where(User.is_blocked.is_(False)))
        users = list(users_result.scalars().all())

    bot = Bot(token=settings.bot_token, default=BOT_DEFAULTS)
    sent = 0
    try:
        for user in users:
            lang = user.language or "vi"
            slots = format_flash_slots_line(product, lang)
            slots_line = f"\n{slots}" if slots else ""
            text = t(
                "flash_sale_notify",
                lang,
                product=product.name,
                list_price=format_price(product.price),
                sale_price=format_price(int(product.sale_price or 0)),
                slots_line=slots_line,
                schedule=_schedule_text(product, lang),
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
                sent += 1
                await asyncio.sleep(0.05)
            except Exception:
                continue
    finally:
        await bot.session.close()

    logger.info("Flash sale notify sent for product %s (%s/%s users)", product_id, sent, len(users))


def schedule_flash_sale_notify(product_id: int) -> None:
    asyncio.create_task(notify_users_flash_sale(product_id))
