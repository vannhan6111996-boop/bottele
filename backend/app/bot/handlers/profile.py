from aiogram import F, Router
from aiogram.types import CallbackQuery
from sqlalchemy import select

from app.bot.keyboards import back_menu_keyboard
from app.core.db import async_session
from app.core.i18n import format_price, t
from app.models import User

router = Router()


@router.callback_query(F.data == "menu:profile")
async def show_profile(callback: CallbackQuery) -> None:
    async with async_session() as session:
        result = await session.execute(select(User).where(User.telegram_id == callback.from_user.id))
        user = result.scalar_one_or_none()
        if not user:
            await callback.answer()
            return
        lang = user.language
        text = t(
            "profile",
            lang,
            telegram_id=user.telegram_id,
            username=user.username or "-",
            language="Tiếng Việt",
            total_spent=format_price(user.total_spent),
            joined=user.created_at.strftime("%d/%m/%Y"),
        )
    await callback.message.edit_text(text, reply_markup=back_menu_keyboard(lang), parse_mode="HTML")
    await callback.answer()
