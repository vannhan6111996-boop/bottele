from aiogram.types import (
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    KeyboardButton,
    ReplyKeyboardMarkup,
    ReplyKeyboardRemove,
)

from app.core.config import settings
from app.core.i18n import t

QUICK_MENU_KEYS = ("menu_shop", "menu_profile", "menu_history", "menu_support")


def get_quick_menu_texts() -> frozenset[str]:
    texts: set[str] = set()
    for key in QUICK_MENU_KEYS:
        texts.add(t(key, "vi"))
    return frozenset(texts)


def resolve_quick_menu_key(text: str) -> str | None:
    for key in QUICK_MENU_KEYS:
        if text == t(key, "vi"):
            return key
    return None


def quick_reply_keyboard(lang: str) -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [
                KeyboardButton(text=t("menu_shop", lang)),
                KeyboardButton(text=t("menu_profile", lang)),
            ],
            [
                KeyboardButton(text=t("menu_history", lang)),
                KeyboardButton(text=t("menu_support", lang)),
            ],
        ],
        resize_keyboard=True,
        is_persistent=True,
    )


def remove_reply_keyboard() -> ReplyKeyboardRemove:
    return ReplyKeyboardRemove()


async def dismiss_reply_keyboard(message) -> None:
    """Hide the persistent reply keyboard without leaving a visible message."""
    sent = await message.answer("\u200b", reply_markup=remove_reply_keyboard())
    try:
        await sent.delete()
    except Exception:
        pass

def main_menu_keyboard(lang: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text=t("menu_shop", lang), callback_data="menu:shop")],
            [
                InlineKeyboardButton(text=t("menu_profile", lang), callback_data="menu:profile"),
                InlineKeyboardButton(text=t("menu_history", lang), callback_data="menu:history"),
            ],
            [InlineKeyboardButton(text=t("menu_support", lang), callback_data="menu:support")],
        ]
    )


def products_keyboard(
    products: list[tuple],
    lang: str,
    page: int,
    total: int,
    per_page: int | None = None,
    *,
    usdt: dict | None = None,
) -> InlineKeyboardMarkup:
    from app.core.config import settings as env_settings
    from app.services.product_preview import build_product_list_label_from_product

    rows = []
    for product, stock in products:
        row_label = build_product_list_label_from_product(product, stock, lang, usdt=usdt)
        rows.append([InlineKeyboardButton(text=row_label[:64], callback_data=f"product:{product.id}")])

    if per_page is not None:
        page_size = per_page or env_settings.products_per_page
        nav = []
        max_page = max(0, (total - 1) // page_size)
        if page > 0:
            nav.append(InlineKeyboardButton(text=t("page_prev", lang), callback_data=f"shop:page:{page - 1}"))
        if page < max_page:
            nav.append(InlineKeyboardButton(text=t("page_next", lang), callback_data=f"shop:page:{page + 1}"))
        if nav:
            rows.append(nav)

    rows.append([InlineKeyboardButton(text=t("refresh_products", lang), callback_data="shop:refresh")])
    rows.append([InlineKeyboardButton(text=t("back_menu", lang), callback_data="menu:main")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def product_quantity_keyboard(lang: str, product_id: int, stock: int) -> InlineKeyboardMarkup:
    presets = [1, 3, 5, 10]
    qty_row = [
        InlineKeyboardButton(text=str(n), callback_data=f"qty:{product_id}:{n}")
        for n in presets
        if n <= stock
    ]
    rows: list[list[InlineKeyboardButton]] = []
    if qty_row:
        rows.append(qty_row)
    rows.append([InlineKeyboardButton(text=t("back_products", lang), callback_data="menu:shop")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def order_confirm_keyboard(lang: str, product_id: int, qty: int, *, has_coupon: bool = False) -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = [
        [InlineKeyboardButton(text=t("pay_qr", lang), callback_data=f"pay:qr:{product_id}:{qty}")],
        [InlineKeyboardButton(text=t("coupon_btn", lang), callback_data=f"coupon:ask:{product_id}:{qty}")],
    ]
    if has_coupon:
        rows.append(
            [InlineKeyboardButton(text=t("coupon_clear_btn", lang), callback_data=f"coupon:clear:{product_id}:{qty}")]
        )
    rows.append([InlineKeyboardButton(text=t("cancel", lang), callback_data="menu:shop")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def pending_order_keyboard(lang: str, order_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text=t("cancel_order_btn", lang), callback_data=f"order:cancel:{order_id}")],
            [InlineKeyboardButton(text=t("back_menu", lang), callback_data="menu:main")],
        ]
    )


def back_menu_keyboard(lang: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[[InlineKeyboardButton(text=t("back_menu", lang), callback_data="menu:main")]]
    )


def contact_admin_keyboard(lang: str, admin_username: str | None) -> InlineKeyboardMarkup:
    username = (admin_username or "").strip().lstrip("@")
    rows: list[list[InlineKeyboardButton]] = []
    if username:
        rows.append(
            [InlineKeyboardButton(text=t("contact_admin_btn", lang), url=f"https://t.me/{username}")]
        )
    rows.append([InlineKeyboardButton(text=t("back_menu", lang), callback_data="menu:shop")])
    return InlineKeyboardMarkup(inline_keyboard=rows)
