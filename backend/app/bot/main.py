import asyncio
import logging

from aiogram import Bot, Dispatcher
from app.bot.defaults import BOT_DEFAULTS
from aiogram.types import BotCommand
from aiogram.fsm.storage.redis import RedisStorage
from sqlalchemy import select

from app.bot.handlers import history, language, profile, quick_commands, shop, start, support
from app.bot.middlewares.antiflood import AntiFloodMiddleware
from app.bot.middlewares.bot_texts import BotTextsMiddleware
from app.core.config import settings
from app.core.db import async_session, init_db
from app.services.db_migrate import run_migrations
from app.core.redis_client import get_redis
from app.services.inventory import expire_pending_orders

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


async def expiry_worker(bot: Bot) -> None:
    while True:
        try:
            async with async_session() as session:
                expired = await expire_pending_orders(session)
                for order in expired:
                    try:
                        from app.core.i18n import t
                        from app.models import User

                        user_result = await session.execute(select(User).where(User.id == order.user_id))
                        user = user_result.scalar_one_or_none()
                        if user:
                            await bot.send_message(
                                user.telegram_id,
                                t("order_expired", user.language, code=order.code),
                                parse_mode="HTML",
                            )
                    except Exception:
                        pass
        except Exception as exc:
            logger.exception("Expiry worker error: %s", exc)
        await asyncio.sleep(60)


async def main() -> None:
    await init_db()
    await run_migrations()

    redis = await get_redis()
    storage = RedisStorage(redis=redis)
    bot = Bot(token=settings.bot_token, default=BOT_DEFAULTS)
    dp = Dispatcher(storage=storage)
    dp.update.outer_middleware(AntiFloodMiddleware())
    dp.update.outer_middleware(BotTextsMiddleware())

    await bot.set_my_commands(
        [BotCommand(command="start", description="Mở menu chính")],
        language_code="vi",
    )

    dp.include_router(start.router)
    dp.include_router(quick_commands.router)
    dp.include_router(shop.router)
    dp.include_router(profile.router)
    dp.include_router(history.router)
    dp.include_router(support.router)
    dp.include_router(language.router)

    asyncio.create_task(expiry_worker(bot))
    logger.info("Bot starting...")
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
