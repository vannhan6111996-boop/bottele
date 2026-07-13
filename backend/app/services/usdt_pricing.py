from __future__ import annotations

from decimal import Decimal

from sqlalchemy.ext.asyncio import AsyncSession

from app.services.exchange_rate import format_usdt_price, get_usdt_vnd_rate, vnd_to_usdt_amount
from app.services.settings_service import get_setting


async def get_usdt_discount_percent(session: AsyncSession) -> int:
    raw = await get_setting(session, "usdt_discount_percent", "10")
    try:
        return max(0, min(50, int(raw)))
    except (TypeError, ValueError):
        return 10


async def get_manual_usdt_rate(session: AsyncSession) -> int | None:
    raw = (await get_setting(session, "usdt_vnd_rate_manual", "")).strip()
    if not raw:
        return None
    try:
        rate = int(raw)
        return rate if rate > 0 else None
    except ValueError:
        return None


async def is_usdt_display_enabled(session: AsyncSession) -> bool:
    raw = (await get_setting(session, "usdt_display_enabled", "true")).strip().lower()
    return raw not in ("0", "false", "no", "off")


async def get_usdt_pricing_context(session: AsyncSession) -> dict:
    if not await is_usdt_display_enabled(session):
        return {"enabled": False, "rate": 0, "discount_percent": 0}
    manual = await get_manual_usdt_rate(session)
    rate = await get_usdt_vnd_rate(manual_rate=manual)
    discount = await get_usdt_discount_percent(session)
    return {"enabled": True, "rate": rate, "discount_percent": discount}


def format_dual_price_line(
    vnd_amount: int,
    *,
    lang: str,
    rate: int,
    discount_percent: int,
    flash_active: bool = False,
    list_vnd: int | None = None,
    sale_vnd: int | None = None,
) -> str:
    from app.core.i18n import format_price, t
    from app.services.flash_sale import format_flash_price_html

    usdt = vnd_to_usdt_amount(vnd_amount, rate, discount_percent=discount_percent)
    usdt_txt = format_usdt_price(usdt, lang)

    if lang == "en":
        if flash_active and list_vnd is not None and sale_vnd is not None:
            list_usdt = format_usdt_price(
                vnd_to_usdt_amount(list_vnd, rate, discount_percent=discount_percent), lang
            )
            return t(
                "product_detail_price_flash_usdt",
                lang,
                list_price=list_usdt,
                sale_price=usdt_txt,
            )
        return t("product_detail_price_usdt", lang, price=usdt_txt)

    vnd_txt = format_price(vnd_amount)
    if flash_active and list_vnd is not None and sale_vnd is not None:
        list_usdt = format_usdt_price(
            vnd_to_usdt_amount(list_vnd, rate, discount_percent=discount_percent), lang
        )
        return t(
            "product_detail_price_flash_dual",
            lang,
            list_vnd=format_price(list_vnd),
            sale_vnd=format_price(sale_vnd),
            list_usdt=list_usdt,
            sale_usdt=usdt_txt,
        )
    return t("product_detail_price_dual", lang, vnd=vnd_txt, usdt=usdt_txt)


def format_list_price_label(
    vnd_amount: int,
    *,
    lang: str,
    rate: int,
    discount_percent: int,
    flash_active: bool = False,
) -> str:
    from app.core.i18n import format_price
    from app.services.exchange_rate import format_usdt_price, vnd_to_usdt_amount

    if lang == "en":
        usdt = vnd_to_usdt_amount(vnd_amount, rate, discount_percent=discount_percent)
        price_txt = format_usdt_price(usdt, lang)
        if flash_active:
            price_txt = f"⚡{price_txt}"
        return price_txt

    vnd_txt = format_price(vnd_amount)
    if flash_active:
        return f"⚡{vnd_txt}"
    return vnd_txt
