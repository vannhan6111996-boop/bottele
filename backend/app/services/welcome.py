from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.i18n import format_price, t
from app.models import User
from app.services.coupon_promo import build_coupon_promo_lines
from app.services.product_preview import UsdtContext
from app.services.settings_service import get_shop_display_name


async def build_start_home_text(session: AsyncSession, user: User) -> str:
    lang = user.language or "vi"
    shop_name = (await get_shop_display_name(session)).strip() or "CATTSHOP"
    username = (user.username or "-").lstrip("@")

    parts = [
        t("start_welcome", lang, shop=shop_name),
        t(
            "start_profile",
            lang,
            telegram_id=user.telegram_id,
            username=username,
            language="Tiếng Việt",
            total_spent=format_price(user.total_spent),
        ),
    ]
    coupon_lines = await build_coupon_promo_lines(session, lang)
    if coupon_lines:
        parts.append("\n".join(coupon_lines))
    return "\n\n".join(parts)


def build_welcome_text(lang: str, welcome_extra: str = "", shop_name: str = "") -> str:
    parts: list[str] = []
    extra = (welcome_extra or "").strip()
    if extra:
        parts.append(extra)

    shop = (shop_name or "").strip()
    if shop:
        tagline = t("welcome_shop_tagline", lang)
        parts.append(f"<b>{shop}</b>\n<i>{tagline}</i>")

    parts.append(t("welcome_guide", lang))
    return "\n\n".join(parts)


def build_shop_catalog_text(
    lang: str,
    shop_name: str,
    *,
    total: int,
    usdt: UsdtContext | None = None,
    page: int = 0,
    per_page: int | None = None,
) -> str:
    shop = (shop_name or "").strip() or ("Cửa hàng" if lang == "vi" else "Shop")
    if per_page is None:
        text = t("shop_catalog_all", lang, shop=shop, total=total)
    else:
        pages = max(1, (total + per_page - 1) // per_page)
        text = t("shop_catalog", lang, shop=shop, page=page + 1, pages=pages, total=total)
    ctx = usdt or {"enabled": False, "rate": 0, "discount_percent": 0}
    if ctx["enabled"] and ctx["rate"] > 0:
        text += "\n" + t("shop_catalog_usdt_note", lang, discount=ctx["discount_percent"])
    return text
