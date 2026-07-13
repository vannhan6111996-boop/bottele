from aiogram import F, Router
from aiogram.filters import Command, StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.types import Message
from sqlalchemy import select

from app.bot.filters.quick_menu import QuickMenuFilter
from app.bot.keyboards import remove_reply_keyboard
from app.bot.menu_flow import (
    send_history,
    send_profile,
    send_shop_menu,
    send_support,
)
from app.bot.states import ShopStates
from app.core.db import async_session
from app.core.i18n import t
from app.models import User

router = Router()


async def dispatch_quick_menu(message: Message, state: FSMContext, key: str) -> None:
    if key == "menu_shop":
        await send_shop_menu(message)
    elif key == "menu_profile":
        await send_profile(message)
    elif key == "menu_history":
        await send_history(message)
    elif key == "menu_support":
        await send_support(message)


@router.message(Command("stop"))
async def cmd_stop(message: Message, state: FSMContext) -> None:
    await state.clear()
    async with async_session() as session:
        result = await session.execute(select(User).where(User.telegram_id == message.from_user.id))
        user = result.scalar_one_or_none()
        lang = user.language if user else "vi"
    await message.answer(t("cmd_stop_done", lang), reply_markup=remove_reply_keyboard())


@router.message(QuickMenuFilter(), StateFilter(None))
async def quick_menu_button(message: Message, state: FSMContext, quick_menu_key: str) -> None:
    await state.clear()
    await dispatch_quick_menu(message, state, quick_menu_key)
