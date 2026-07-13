from aiogram import Router
from aiogram.filters import CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.types import Message

from app.bot.menu_flow import send_main_menu
from app.core.db import async_session
from app.core.i18n import DEFAULT_LANG, t
from app.services.inventory import get_or_create_user

router = Router()


@router.message(CommandStart())
async def cmd_start(message: Message, state: FSMContext) -> None:
    await state.clear()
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
        if user.language != DEFAULT_LANG or not user.language_confirmed:
            user.language = DEFAULT_LANG
            user.language_confirmed = True
            await session.commit()
            await session.refresh(user)

    await send_main_menu(message)
