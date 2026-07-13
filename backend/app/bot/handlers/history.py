from aiogram import F, Router
from aiogram.types import CallbackQuery
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.bot.keyboards import back_menu_keyboard
from app.core.db import async_session
from app.models import Order, User
from app.services.order_history import build_user_order_history_text

router = Router()


@router.callback_query(F.data == "menu:history")
async def show_history(callback: CallbackQuery) -> None:
    async with async_session() as session:
        result = await session.execute(select(User).where(User.telegram_id == callback.from_user.id))
        user = result.scalar_one_or_none()
        if not user:
            await callback.answer()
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
    await callback.message.edit_text(text, reply_markup=back_menu_keyboard(lang), parse_mode="HTML")
    await callback.answer()
