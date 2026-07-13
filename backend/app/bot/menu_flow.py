from __future__ import annotations

from aiogram.types import CallbackQuery, Message
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.bot.keyboards import (
    back_menu_keyboard,
    main_menu_keyboard,
    products_keyboard,
    remove_reply_keyboard,
)
from app.core.db import async_session
from app.core.i18n import format_price, t
from app.models import Order, User
from app.services.inventory import get_or_create_user, list_active_products
from app.services.order_history import build_user_order_history_text
from app.services.settings_service import get_setting
from app.services.usdt_pricing import get_usdt_pricing_context
from app.services.welcome import build_shop_catalog_text, build_start_home_text

STATUS_KEYS = {
    "pending": "status_pending",
    "paid": "status_paid",
    "delivered": "status_delivered",
    "expired": "status_expired",
    "canceled": "status_canceled",
}


async def _user_lang(telegram_id: int) -> tuple[User | None, str]:
    async with async_session() as session:
        result = await session.execute(select(User).where(User.telegram_id == telegram_id))
        user = result.scalar_one_or_none()
        if not user:
            return None, "vi"
        return user, user.language


async def send_main_menu(message: Message) -> None:
    async with async_session() as session:
        user = await get_or_create_user(
            session,
            telegram_id=message.from_user.id,
            username=message.from_user.username,
            first_name=message.from_user.first_name,
        )
        if user.is_blocked:
            await message.answer(t("blocked", user.language))
            return
        lang = user.language
        text = await build_start_home_text(session, user)

    await message.answer(text, reply_markup=remove_reply_keyboard(), parse_mode="HTML")
    await message.answer(
        t("start_menu_hint", lang),
        reply_markup=main_menu_keyboard(lang),
        parse_mode="HTML",
    )


async def send_shop_menu(message: Message, page: int = 0) -> None:
    async with async_session() as session:
        user = await get_or_create_user(
            session,
            telegram_id=message.from_user.id,
            username=message.from_user.username,
            first_name=message.from_user.first_name,
        )
        if not user or user.is_blocked:
            await message.answer(t("blocked", "vi"))
            return
        lang = user.language
        from app.services.settings_service import get_shop_display_name

        shop_name = await get_shop_display_name(session)
        usdt = await get_usdt_pricing_context(session)
        products, total = await list_active_products(session, 0, None)

    if not products:
        await message.answer(t("no_products", lang), reply_markup=main_menu_keyboard(lang), parse_mode="HTML")
        return

    await message.answer(
        build_shop_catalog_text(lang, shop_name, total=total, usdt=usdt, per_page=None),
        reply_markup=products_keyboard(products, lang, 0, total, None, usdt=usdt),
        parse_mode="HTML",
    )


async def send_profile(message: Message) -> None:
    async with async_session() as session:
        result = await session.execute(select(User).where(User.telegram_id == message.from_user.id))
        user = result.scalar_one_or_none()
        if not user:
            return
        lang = user.language
        profile_body = t(
            "start_profile",
            lang,
            telegram_id=user.telegram_id,
            username=(user.username or "-").lstrip("@"),
            language="Tiếng Việt",
            total_spent=format_price(user.total_spent),
        )
        text = f"{t('menu_profile', lang)}\n\n{profile_body}"
    await message.answer(text, reply_markup=back_menu_keyboard(lang), parse_mode="HTML")


async def send_support(message: Message) -> None:
    async with async_session() as session:
        result = await session.execute(select(User).where(User.telegram_id == message.from_user.id))
        user = result.scalar_one_or_none()
        if not user:
            return
        lang = user.language
        content = await get_setting(session, "support_content")
    await message.answer(
        t("support", lang, content=content),
        reply_markup=back_menu_keyboard(lang),
        parse_mode="HTML",
    )


async def send_history(message: Message) -> None:
    async with async_session() as session:
        result = await session.execute(select(User).where(User.telegram_id == message.from_user.id))
        user = result.scalar_one_or_none()
        if not user:
            return
        lang = user.language
        orders_result = await session.execute(
            select(Order)
            .options(selectinload(Order.product), selectinload(Order.inventory_items))
            .where(Order.user_id == user.id)
            .order_by(Order.created_at.desc())
            .limit(20)
        )
        orders = list(orders_result.scalars().all())

    text = build_user_order_history_text(user, orders, lang)
    await message.answer(text, reply_markup=back_menu_keyboard(lang), parse_mode="HTML")


async def edit_main_menu(callback: CallbackQuery, user: User) -> None:
    lang = user.language
    async with async_session() as session:
        text = await build_start_home_text(session, user)
    await callback.message.edit_text(
        f"{text}\n\n{t('start_menu_hint', lang)}",
        reply_markup=main_menu_keyboard(lang),
        parse_mode="HTML",
    )
