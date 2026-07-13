from __future__ import annotations



import logging



from aiogram import Bot

from aiogram.types import BufferedInputFile

from app.bot.defaults import BOT_DEFAULTS

from aiogram.exceptions import TelegramBadRequest



from app.core.config import settings

from app.core.i18n import t

from app.models import Order

from app.services.admin_events import publish_sale_event

from app.services.delivery_format import is_json_file_product, merge_order_json_file

from app.services.payments import format_delivery_message



logger = logging.getLogger(__name__)





def build_delivery_text(order: Order, lang: str) -> str:

    product = order.product

    if product and is_json_file_product(product):

        accounts = t("delivery_json_attached", lang, qty=order.quantity)

    else:

        accounts = format_delivery_message(order)

    text = t(

        "delivery",

        lang,

        code=order.code,

        product=order.product.name if order.product else "-",

        qty=order.quantity,

        accounts=accounts,

    )

    guide = (order.product.usage_guide or "").strip() if order.product else ""

    if guide:

        text += t("delivery_usage_guide", lang, guide=guide)

    return text





async def clear_payment_messages(bot: Bot, order: Order) -> None:

    if not order.payment_chat_id:

        return

    chat_id = order.payment_chat_id

    for message_id in (order.qr_message_id, order.payment_info_message_id):

        if not message_id:

            continue

        try:

            await bot.delete_message(chat_id, message_id)

        except TelegramBadRequest:

            pass

        except Exception as exc:

            logger.debug("Could not delete payment message %s: %s", message_id, exc)





async def notify_user_delivery(order: Order, *, redeliver: bool = False) -> None:

    if not redeliver:

        await publish_sale_event(order)



    bot = Bot(token=settings.bot_token, default=BOT_DEFAULTS)

    try:

        lang = order.user.language if order.user else "vi"

        if not redeliver:

            await clear_payment_messages(bot, order)

            await bot.send_message(

                order.user.telegram_id,

                t("payment_success", lang, code=order.code),

                parse_mode="HTML",

            )



        delivery_text = build_delivery_text(order, lang)

        product = order.product

        if product and is_json_file_product(product):

            file_bytes, filename = merge_order_json_file(order)

            await bot.send_message(order.user.telegram_id, delivery_text, parse_mode="HTML")

            await bot.send_document(

                order.user.telegram_id,

                BufferedInputFile(file_bytes, filename),

                caption=t("delivery_json_caption", lang, code=order.code, qty=order.quantity),

            )

        else:

            await bot.send_message(order.user.telegram_id, delivery_text, parse_mode="HTML")

    finally:

        await bot.session.close()


