from aiogram import Bot, F, Router
from app.bot.defaults import BOT_DEFAULTS
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from sqlalchemy import select

from app.bot.filters.quick_menu import QuickMenuFilter
from app.bot.keyboards import (
    contact_admin_keyboard,
    dismiss_reply_keyboard,
    main_menu_keyboard,
    pending_order_keyboard,
    product_quantity_keyboard,
    products_keyboard,
)
from app.bot.menu_flow import edit_main_menu, send_shop_menu
from app.bot.order_flow import apply_coupon_code, place_order, show_order_confirm
from app.bot.states import ShopStates
from app.core.config import settings
from app.core.db import async_session
from app.core.i18n import format_price, t
from app.services.flash_sale import get_pending_flash_units
from app.services.product_preview import build_product_detail_from_product
from app.models import Order, OrderStatus, Product, User
from app.services.coupons import CouponError, get_coupon_by_code, release_coupon_usage
from app.services.inventory import (
    build_qr_url,
    create_pending_order,
    get_sold_count,
    get_stock_count,
    list_active_products,
    release_order_inventory,
)
from app.services.settings_service import (
    get_order_expire_minutes,
    get_setting,
    get_shop_display_name,
)
from app.services.usdt_pricing import get_usdt_pricing_context
from app.services.telegram_delivery import clear_payment_messages
from app.services.welcome import build_shop_catalog_text

router = Router()


async def _get_user(session, telegram_id: int) -> User | None:
    result = await session.execute(select(User).where(User.telegram_id == telegram_id))
    return result.scalar_one_or_none()


@router.callback_query(F.data == "menu:main")
async def show_main_menu(callback: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    async with async_session() as session:
        user = await _get_user(session, callback.from_user.id)
        if not user or user.is_blocked:
            await callback.answer(t("blocked", "vi"), show_alert=True)
            return
        lang = user.language
    await edit_main_menu(callback, user)
    await dismiss_reply_keyboard(callback.message)
    await callback.answer()


@router.callback_query(F.data.in_({"menu:shop", "shop:refresh"}))
@router.callback_query(F.data.startswith("shop:page:"))
async def show_products(callback: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    page = 0
    if callback.data.startswith("shop:page:"):
        page = int(callback.data.split(":")[-1])

    async with async_session() as session:
        user = await _get_user(session, callback.from_user.id)
        if not user:
            await callback.answer()
            return
        lang = user.language
        shop_name = await get_shop_display_name(session)
        usdt = await get_usdt_pricing_context(session)
        products, total = await list_active_products(session, 0, None)

    if not products:
        await callback.message.edit_text(
            t("no_products", lang),
            reply_markup=main_menu_keyboard(lang),
        )
        await callback.answer()
        return

    await callback.message.edit_text(
        build_shop_catalog_text(lang, shop_name, total=total, usdt=usdt, per_page=None),
        reply_markup=products_keyboard(products, lang, 0, total, None, usdt=usdt),
        parse_mode="HTML",
    )
    await callback.answer()


@router.callback_query(F.data.startswith("product:"))
async def show_product_detail(callback: CallbackQuery, state: FSMContext) -> None:
    product_id = int(callback.data.split(":")[1])
    async with async_session() as session:
        user = await _get_user(session, callback.from_user.id)
        if not user:
            await callback.answer()
            return
        lang = user.language
        result = await session.execute(select(Product).where(Product.id == product_id))
        product = result.scalar_one_or_none()
        if not product:
            await callback.answer("Not found", show_alert=True)
            return
        stock = await get_stock_count(session, product.id)
        sold = await get_sold_count(session, product.id)
        pending_flash = await get_pending_flash_units(session, product.id)
        admin_username = await get_setting(session, "admin_telegram")
        usdt = await get_usdt_pricing_context(session)

    if product.requires_admin_contact:
        text = build_product_detail_from_product(
            product,
            stock=stock,
            sold=sold,
            lang=lang,
            usdt=usdt,
            pending_flash_units=pending_flash,
        )
        await state.clear()
        await callback.message.edit_text(
            text,
            reply_markup=contact_admin_keyboard(lang, admin_username),
            parse_mode="HTML",
        )
        if not (admin_username or "").strip().lstrip("@"):
            await callback.message.answer(t("product_admin_no_username", lang))
        await callback.answer()
        return

    if stock == 0:
        await callback.answer(t("out_of_stock", lang), show_alert=True)
        return

    text = build_product_detail_from_product(
        product,
        stock=stock,
        sold=sold,
        lang=lang,
        usdt=usdt,
        pending_flash_units=pending_flash,
    )
    text += t("choose_quantity", lang, max=stock)
    await state.set_state(ShopStates.waiting_quantity)
    await state.update_data(product_id=product_id, max_qty=stock)
    await callback.message.edit_text(
        text,
        reply_markup=product_quantity_keyboard(lang, product_id, stock),
        parse_mode="HTML",
    )
    await callback.answer()


@router.callback_query(F.data.startswith("qty:"))
async def quick_select_quantity(callback: CallbackQuery, state: FSMContext) -> None:
    _, product_id_str, qty_str = callback.data.split(":")
    product_id = int(product_id_str)
    qty = int(qty_str)
    await place_order(callback, state, product_id, qty)


@router.message(QuickMenuFilter(), ShopStates.waiting_quantity)
async def quantity_quick_menu(message: Message, state: FSMContext, quick_menu_key: str) -> None:
    await state.clear()
    from app.bot.handlers.quick_commands import dispatch_quick_menu

    await dispatch_quick_menu(message, state, quick_menu_key)


@router.message(ShopStates.waiting_quantity)
async def process_quantity(message: Message, state: FSMContext) -> None:

    data = await state.get_data()
    max_qty = int(data.get("max_qty", 1))
    product_id = int(data["product_id"])

    try:
        qty = int(message.text.strip())
    except (ValueError, AttributeError):
        async with async_session() as session:
            user = await _get_user(session, message.from_user.id)
            lang = user.language if user else "vi"
        await message.answer(t("invalid_quantity", lang, max=max_qty))
        return

    if qty < 1 or qty > max_qty:
        async with async_session() as session:
            user = await _get_user(session, message.from_user.id)
            lang = user.language if user else "vi"
        await message.answer(t("invalid_quantity", lang, max=max_qty))
        return

    await place_order(message, state, product_id, qty)


@router.callback_query(F.data.startswith("coupon:ask:"))
async def ask_coupon(callback: CallbackQuery, state: FSMContext) -> None:
    _, _, product_id_str, qty_str = callback.data.split(":")
    product_id = int(product_id_str)
    qty = int(qty_str)
    async with async_session() as session:
        user = await _get_user(session, callback.from_user.id)
        lang = user.language if user else "vi"
    await state.set_state(ShopStates.waiting_coupon)
    await state.update_data(product_id=product_id, qty=qty)
    await callback.message.answer(t("coupon_ask", lang))
    await callback.answer()


@router.callback_query(F.data.startswith("coupon:clear:"))
async def clear_coupon(callback: CallbackQuery, state: FSMContext) -> None:
    _, _, product_id_str, qty_str = callback.data.split(":")
    await show_order_confirm(
        callback,
        state,
        product_id=int(product_id_str),
        qty=int(qty_str),
        coupon=None,
    )


@router.message(ShopStates.waiting_coupon)
async def process_coupon(message: Message, state: FSMContext) -> None:
    text = (message.text or "").strip()
    if text.lower() in {"/cancel", "cancel", "hủy", "huy"}:
        data = await state.get_data()
        product_id = int(data.get("product_id", 0))
        qty = int(data.get("qty", 0))
        if product_id and qty:
            await show_order_confirm(message, state, product_id=product_id, qty=qty, coupon=None)
        else:
            await state.clear()
        return
    await apply_coupon_code(message, state, text)


@router.callback_query(F.data.startswith("pay:qr:"))
async def pay_via_qr(callback: CallbackQuery, state: FSMContext) -> None:
    _, _, product_id_str, qty_str = callback.data.split(":")
    product_id = int(product_id_str)
    qty = int(qty_str)

    async with async_session() as session:
        user = await _get_user(session, callback.from_user.id)
        if not user:
            await callback.answer()
            return
        lang = user.language
        result = await session.execute(select(Product).where(Product.id == product_id))
        product = result.scalar_one_or_none()
        if not product:
            await callback.answer("Not found", show_alert=True)
            return

        data = await state.get_data()
        coupon = None
        coupon_code = (data.get("coupon_code") or "").strip()
        if coupon_code:
            coupon = await get_coupon_by_code(session, coupon_code)

        try:
            order = await create_pending_order(session, user, product, qty, coupon=coupon)
        except CouponError as exc:
            await callback.answer(t(exc.key, lang, **exc.kwargs), show_alert=True)
            return
        if not order:
            await callback.answer(t("insufficient_stock", lang), show_alert=True)
            return
        expire_minutes = await get_order_expire_minutes(session)
        order.payment_chat_id = callback.message.chat.id
        order.payment_info_message_id = callback.message.message_id
        await session.commit()
        order_id = order.id

    await state.clear()
    qr_url = build_qr_url(order.total_amount, order.code)
    text = t(
        "payment_info",
        lang,
        code=order.code,
        amount=format_price(order.total_amount),
        minutes=expire_minutes,
    )

    await callback.message.edit_text(text, parse_mode="HTML")
    photo_msg = await callback.message.answer_photo(
        qr_url,
        caption=f"<code>{order.code}</code>",
        parse_mode="HTML",
        reply_markup=pending_order_keyboard(lang, order_id),
    )
    async with async_session() as session:
        result = await session.execute(select(Order).where(Order.id == order_id))
        db_order = result.scalar_one_or_none()
        if db_order:
            db_order.qr_message_id = photo_msg.message_id
            await session.commit()
    await callback.answer()


@router.callback_query(F.data.startswith("order:cancel:"))
async def user_cancel_order(callback: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    order_id = int(callback.data.split(":")[-1])
    async with async_session() as session:
        user = await _get_user(session, callback.from_user.id)
        if not user:
            await callback.answer()
            return
        lang = user.language
        welcome_extra = await get_setting(session, "welcome_extra", "")
        shop_name = await get_shop_display_name(session)
        result = await session.execute(select(Order).where(Order.id == order_id, Order.user_id == user.id))
        order = result.scalar_one_or_none()
        if not order or order.status != OrderStatus.pending:
            await callback.answer(t("order_expired", lang, code="—"), show_alert=True)
            return
        code = order.code
        order.status = OrderStatus.canceled
        await release_coupon_usage(session, order)
        await release_order_inventory(session, order.id)
        await session.commit()
        order_for_cleanup = order

    bot = Bot(token=settings.bot_token, default=BOT_DEFAULTS)
    try:
        await clear_payment_messages(bot, order_for_cleanup)
    finally:
        await bot.session.close()

    await callback.answer(t("order_canceled_by_user", lang, code=code), show_alert=True)
    await callback.message.answer(
        build_welcome_text(lang, welcome_extra, shop_name),
        reply_markup=main_menu_keyboard(lang),
        parse_mode="HTML",
    )
    await dismiss_reply_keyboard(callback.message)
