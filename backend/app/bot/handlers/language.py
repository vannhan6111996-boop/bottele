from aiogram import F, Router
from aiogram.types import CallbackQuery
from sqlalchemy import select

from app.bot.menu_flow import edit_main_menu
from app.core.db import async_session
from app.core.i18n import DEFAULT_LANG
from app.models import User

router = Router()


@router.callback_query(F.data.in_(["menu:language", "lang:vi", "lang:en"]))
async def deprecated_language_callbacks(callback: CallbackQuery) -> None:
    """Backward compat for old inline keyboards — bot is Vietnamese-only now."""
    async with async_session() as session:
        result = await session.execute(select(User).where(User.telegram_id == callback.from_user.id))
        user = result.scalar_one_or_none()
        if user and (user.language != DEFAULT_LANG or not user.language_confirmed):
            user.language = DEFAULT_LANG
            user.language_confirmed = True
            await session.commit()
            await session.refresh(user)
        if not user:
            await callback.answer()
            return
    await edit_main_menu(callback, user)
    await callback.answer()
