from __future__ import annotations

from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from sqlalchemy import select

from app.bot.keyboards import order_confirm_keyboard
from app.core.db import async_session
from app.core.i18n import format_price, t
from app.models import Coupon, Product, User
from app.services.coupons import CouponError, validate_coupon
from app.services.flash_sale import format_order_flash_lines, resolve_flash_order


def _discount_line(lang: str, discount: int, coupon_code: str) -> str:
    if discount <= 0 or not coupon_code:
        return ""
    return t("order_discount_line", lang, discount=format_price(discount), coupon_code=coupon_code)


async def show_order_confirm(
    target: Message | CallbackQuery,
    state: FSMContext,
    *,
    product_id: int,
    qty: int,
    coupon: Coupon | None = None,
) -> bool:
    user_tg = target.from_user.id if target.from_user else 0
    async with async_session() as session:
        result = await session.execute(select(User).where(User.telegram_id == user_tg))
        user = result.scalar_one_or_none()
        if not user:
            return False
        lang = user.language
        result = await session.execute(select(Product).where(Product.id == product_id))
        product = result.scalar_one_or_none()
        if not product:
            if isinstance(target, CallbackQuery):
                await target.answer("Not found", show_alert=True)
            return False

        pricing = await resolve_flash_order(session, product, qty, coupon=coupon)
        flash_lines = format_order_flash_lines(
            lang,
            flash_discount=pricing["flash_discount"],
            flash_qty=pricing["flash_qty"],
            regular_qty=pricing["regular_qty"],
            flash_window_active=pricing["flash_window_active"],
            flash_limit=pricing["flash_limit"],
        )
        text = t(
            "order_confirm",
            lang,
            product=product.name,
            qty=qty,
            subtotal=format_price(pricing["subtotal"]),
            discount_line=flash_lines + _discount_line(lang, pricing["coupon_discount"], coupon.code if coupon else ""),
            total=format_price(pricing["total"]),
        )

    await state.set_state(None)
    await state.update_data(
        product_id=product_id,
        qty=qty,
        coupon_id=coupon.id if coupon else None,
        coupon_code=coupon.code if coupon else None,
    )
    keyboard = order_confirm_keyboard(lang, product.id, qty, has_coupon=coupon is not None)
    if isinstance(target, CallbackQuery):
        await target.message.answer(text, reply_markup=keyboard, parse_mode="HTML")
        await target.answer()
    else:
        await target.answer(text, reply_markup=keyboard, parse_mode="HTML")
    return True


async def place_order(
    target: Message | CallbackQuery,
    state: FSMContext,
    product_id: int,
    qty: int,
) -> bool:
    user_tg = target.from_user.id if target.from_user else 0
    async with async_session() as session:
        result = await session.execute(select(User).where(User.telegram_id == user_tg))
        user = result.scalar_one_or_none()
        if not user:
            return False
        lang = user.language
        data = await state.get_data()
        max_qty = int(data.get("max_qty", qty))
        if qty < 1 or qty > max_qty:
            text = t("invalid_quantity", lang, max=max_qty)
            if isinstance(target, CallbackQuery):
                await target.answer(text, show_alert=True)
            else:
                await target.answer(text)
            return False

    await state.update_data(coupon_id=None, coupon_code=None)
    return await show_order_confirm(target, state, product_id=product_id, qty=qty, coupon=None)


async def apply_coupon_code(message: Message, state: FSMContext, code: str) -> None:
    data = await state.get_data()
    product_id = int(data.get("product_id", 0))
    qty = int(data.get("qty", 0))
    if not product_id or not qty:
        await state.clear()
        return

    async with async_session() as session:
        result = await session.execute(select(User).where(User.telegram_id == message.from_user.id))
        user = result.scalar_one_or_none()
        if not user:
            return
        lang = user.language
        result = await session.execute(select(Product).where(Product.id == product_id))
        product = result.scalar_one_or_none()
        if not product:
            await message.answer("Not found")
            await state.clear()
            return
        pricing = await resolve_flash_order(session, product, qty)
        try:
            coupon = await validate_coupon(
                session,
                code=code,
                user_id=user.id,
                product_id=product.id,
                quantity=qty,
                unit_price=pricing["avg_unit"],
            )
        except CouponError as exc:
            await message.answer(t(exc.key, lang, **exc.kwargs))
            return
        pricing = await resolve_flash_order(session, product, qty, coupon=coupon)
        saved = pricing["flash_discount"] + pricing["coupon_discount"]
        await message.answer(
            t("coupon_applied", lang, code=coupon.code, discount=format_price(saved)),
            parse_mode="HTML",
        )

    await show_order_confirm(message, state, product_id=product_id, qty=qty, coupon=coupon)
