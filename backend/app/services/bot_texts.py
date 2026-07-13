from __future__ import annotations

import json
from contextvars import ContextVar
from dataclasses import dataclass

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.i18n import DEFAULT_LANG, MESSAGES, normalize_lang
from app.core.redis_client import get_redis
from app.services.settings_service import get_setting, set_setting

BOT_TEXTS_CACHE_KEY = "config:bot_texts"
BOT_TEXTS_CACHE_TTL = 60
SETTING_KEY = "bot_text_overrides"

_overrides_ctx: ContextVar[dict[str, dict[str, str]] | None] = ContextVar("bot_text_overrides", default=None)

QUICK_MENU_KEYS = ("menu_shop", "menu_profile", "menu_history", "menu_support")


@dataclass(frozen=True)
class BotTextMeta:
    key: str
    label: str
    group: str
    placeholders: str


BOT_TEXT_GROUPS: list[tuple[str, str]] = [
    ("welcome", "Chào mừng & menu"),
    ("shop", "Mua hàng"),
    ("payment", "Thanh toán & giao hàng"),
    ("account", "Hồ sơ & hỗ trợ"),
]

BOT_TEXT_CATALOG: list[BotTextMeta] = [
    BotTextMeta("welcome_guide", "Hướng dẫn /start", "welcome", ""),
    BotTextMeta("quick_keyboard_hint", "Gợi ý bàn phím nhanh", "welcome", ""),
    BotTextMeta("menu_shop", "Nút Menu sản phẩm", "welcome", ""),
    BotTextMeta("menu_profile", "Nút Hồ sơ", "welcome", ""),
    BotTextMeta("menu_history", "Nút Lịch sử mua", "welcome", ""),
    BotTextMeta("menu_support", "Nút Hỗ trợ", "welcome", ""),
    BotTextMeta("back_menu", "Nút Menu chính", "welcome", ""),
    BotTextMeta("no_products", "Không có sản phẩm", "shop", ""),
    BotTextMeta("out_of_stock", "Hết hàng", "shop", ""),
    BotTextMeta(
        "product_detail",
        "Chi tiết sản phẩm",
        "shop",
        "{price}, {warranty}, {stock}, {sold}, {description}",
    ),
    BotTextMeta("choose_quantity", "Chọn số lượng", "shop", "{max}"),
    BotTextMeta("order_confirm", "Xác nhận đơn", "shop", "{product}, {qty}, {subtotal}, {total}"),
    BotTextMeta("pay_qr", "Nút Thanh toán QR", "shop", ""),
    BotTextMeta("payment_info", "Thông tin thanh toán", "payment", "{code}, {amount}, {minutes}"),
    BotTextMeta("payment_success", "Thanh toán thành công", "payment", "{code}"),
    BotTextMeta("delivery", "Giao hàng", "payment", "{code}, {product}, {qty}, {accounts}"),
    BotTextMeta(
        "stock_restock",
        "Thông báo có hàng mới",
        "shop",
        "{product}, {price}, {added}, {stock}",
    ),
    BotTextMeta(
        "flash_sale_notify",
        "Thông báo flash sale",
        "shop",
        "{product}, {list_price}, {sale_price}, {schedule}",
    ),
    BotTextMeta("profile", "Hồ sơ khách", "account", "{telegram_id}, {username}, {language}, {total_spent}, {joined}"),
    BotTextMeta("history_empty", "Lịch sử trống", "account", ""),
    BotTextMeta("support", "Khung hỗ trợ", "account", "{content}"),
    BotTextMeta("blocked", "Tài khoản bị chặn", "account", ""),
]

CUSTOMIZABLE_KEYS = frozenset(m.key for m in BOT_TEXT_CATALOG)


def set_overrides_context(overrides: dict[str, dict[str, str]] | None) -> None:
    _overrides_ctx.set(overrides)


def get_overrides_context() -> dict[str, dict[str, str]] | None:
    return _overrides_ctx.get()


def resolve_text(key: str, lang: str, overrides: dict[str, dict[str, str]] | None, **kwargs: str | int) -> str:
    lang = normalize_lang(lang)
    text: str | None = None
    if overrides and key in overrides:
        entry = overrides[key]
        text = (entry.get(lang) or entry.get(DEFAULT_LANG) or "").strip() or None
    if not text:
        entry = MESSAGES.get(key, {})
        text = entry.get(lang) or entry.get(DEFAULT_LANG) or key
    if kwargs:
        return text.format(**kwargs)
    return text


async def _load_overrides_from_db(session: AsyncSession) -> dict[str, dict[str, str]]:
    raw = await get_setting(session, SETTING_KEY, "{}")
    try:
        data = json.loads(raw or "{}")
    except json.JSONDecodeError:
        return {}
    if not isinstance(data, dict):
        return {}
    cleaned: dict[str, dict[str, str]] = {}
    for key, langs in data.items():
        if key not in CUSTOMIZABLE_KEYS or not isinstance(langs, dict):
            continue
        vi = str(langs.get("vi") or "").strip()
        en = str(langs.get("en") or "").strip()
        if vi or en:
            cleaned[key] = {"vi": vi, "en": en}
    return cleaned


async def get_bot_text_overrides(session: AsyncSession | None = None) -> dict[str, dict[str, str]]:
    redis = await get_redis()
    cached = await redis.get(BOT_TEXTS_CACHE_KEY)
    if cached:
        data = json.loads(cached)
        if isinstance(data, dict):
            return data

    if session is None:
        from app.core.db import async_session

        async with async_session() as session:
            overrides = await _load_overrides_from_db(session)
    else:
        overrides = await _load_overrides_from_db(session)

    await redis.setex(BOT_TEXTS_CACHE_KEY, BOT_TEXTS_CACHE_TTL, json.dumps(overrides))
    return overrides


async def save_bot_text_overrides(session: AsyncSession, overrides: dict[str, dict[str, str]]) -> None:
    cleaned: dict[str, dict[str, str]] = {}
    for key, langs in overrides.items():
        if key not in CUSTOMIZABLE_KEYS or not isinstance(langs, dict):
            continue
        vi = str(langs.get("vi") or "").strip()
        en = str(langs.get("en") or "").strip()
        if vi or en:
            cleaned[key] = {"vi": vi, "en": en}
    await set_setting(session, SETTING_KEY, json.dumps(cleaned, ensure_ascii=False))
    await invalidate_bot_texts_cache()


async def invalidate_bot_texts_cache() -> None:
    redis = await get_redis()
    await redis.delete(BOT_TEXTS_CACHE_KEY)


def catalog_for_api(overrides: dict[str, dict[str, str]]) -> list[dict]:
    items: list[dict] = []
    for meta in BOT_TEXT_CATALOG:
        default_vi = MESSAGES.get(meta.key, {}).get("vi", "")
        default_en = MESSAGES.get(meta.key, {}).get("en", "")
        custom = overrides.get(meta.key, {})
        items.append(
            {
                "key": meta.key,
                "label": meta.label,
                "group": meta.group,
                "placeholders": meta.placeholders,
                "default_vi": default_vi,
                "default_en": default_en,
                "custom_vi": custom.get("vi", ""),
                "custom_en": custom.get("en", ""),
            }
        )
    return items


async def resolve_quick_menu_key(session: AsyncSession, text: str) -> str | None:
    if not text:
        return None
    overrides = await get_bot_text_overrides(session)
    for key in QUICK_MENU_KEYS:
        if text == resolve_text(key, DEFAULT_LANG, overrides):
            return key
    return None


async def quick_menu_texts(session: AsyncSession) -> frozenset[str]:
    overrides = await get_bot_text_overrides(session)
    texts: set[str] = set()
    for key in QUICK_MENU_KEYS:
        texts.add(resolve_text(key, DEFAULT_LANG, overrides))
    return frozenset(texts)
