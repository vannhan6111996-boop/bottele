from aiogram import F, Router
from aiogram.types import CallbackQuery
from sqlalchemy import select

from app.bot.keyboards import back_menu_keyboard
from app.core.db import async_session
from app.core.i18n import t
from app.models import User
from app.services.settings_service import get_setting

router = Router()


@router.callback_query(F.data == "menu:support")
async def show_support(callback: CallbackQuery) -> None:
    async with async_session() as session:
        result = await session.execute(select(User).where(User.telegram_id == callback.from_user.id))
        user = result.scalar_one_or_none()
        if not user:
            await callback.answer()
            return
        lang = user.language
        content = await get_setting(session, "support_content")
    text = t("support", lang, content=content)
    await callback.message.edit_text(text, reply_markup=back_menu_keyboard(lang), parse_mode="HTML")
    await callback.answer()
