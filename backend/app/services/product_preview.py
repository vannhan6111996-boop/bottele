from __future__ import annotations

from typing import TypedDict

from app.core.i18n import format_price, t
from app.models import Product
from app.services.flash_sale import (
    format_flash_price_html,
    format_flash_slots_line,
    get_effective_unit_price,
    is_flash_sale_active,
    is_flash_sale_window_active,
)
from app.services.usdt_pricing import format_dual_price_line, format_list_price_label
from app.services.warranty import format_warranty_label, format_warranty_short


class UsdtContext(TypedDict):
    enabled: bool
    rate: int
    discount_percent: int


def _empty_usdt() -> UsdtContext:
    return {"enabled": False, "rate": 0, "discount_percent": 0}


def build_product_detail_html(
    *,
    name: str,
    description: str,
    price: int,
    stock: int,
    sold: int,
    warranty_type: str,
    warranty_custom: str | None = None,
    requires_admin_contact: bool = False,
    usage_guide: str | None = None,
    lang: str = "vi",
    list_price: int | None = None,
    sale_price: int | None = None,
    flash_active: bool = False,
    slots_line: str = "",
    usdt: UsdtContext | None = None,
) -> str:
    warranty = format_warranty_label(warranty_type, warranty_custom, lang)
    ctx = usdt or _empty_usdt()

    if ctx["enabled"] and ctx["rate"] > 0:
        price_line = format_dual_price_line(
            price,
            lang=lang,
            rate=ctx["rate"],
            discount_percent=ctx["discount_percent"],
            flash_active=flash_active,
            list_vnd=list_price,
            sale_vnd=sale_price,
        )
        if lang == "vi":
            price_line += "\n" + t(
                "usdt_promo_note",
                lang,
                discount=ctx["discount_percent"],
            )
    elif flash_active and list_price is not None and sale_price is not None:
        price_line = format_flash_price_html(list_price, sale_price, lang)
    else:
        price_line = t("product_detail_price", lang, price=format_price(price))

    body = t(
        "product_detail",
        lang,
        price_line=price_line,
        slots_line=slots_line,
        stock=stock,
        sold=sold,
        warranty=warranty,
        description=description or "-",
    )
    guide = (usage_guide or "").strip()
    if guide:
        body += t("product_usage_guide", lang, guide=guide)
    if requires_admin_contact:
        body += t("product_admin_notice", lang)
    return f"<b>{name}</b>\n\n{body}"


def build_product_detail_from_product(
    product: Product,
    *,
    stock: int,
    sold: int,
    lang: str = "vi",
    usdt: UsdtContext | None = None,
    pending_flash_units: int = 0,
) -> str:
    flash = is_flash_sale_active(product, pending_units=pending_flash_units)
    effective = get_effective_unit_price(product, pending_units=pending_flash_units)
    slots_line = format_flash_slots_line(product, lang, pending_units=pending_flash_units)
    if slots_line:
        slots_line += "\n"
    return build_product_detail_html(
        name=product.name,
        description=product.description or "",
        price=effective,
        stock=stock,
        sold=sold,
        warranty_type=product.warranty_type or "1d",
        warranty_custom=product.warranty_custom or None,
        requires_admin_contact=bool(product.requires_admin_contact),
        usage_guide=product.usage_guide,
        lang=lang,
        list_price=product.price if flash or is_flash_sale_window_active(product) else None,
        sale_price=int(product.sale_price or product.price) if flash else None,
        flash_active=flash,
        slots_line=slots_line,
        usdt=usdt,
    )


def build_quantity_prompt(max_qty: int, lang: str = "vi", *, requires_admin_contact: bool = False) -> str:
    if requires_admin_contact:
        return ""
    return t("enter_quantity", lang, max=max_qty)


def _fit_button_label(name: str, meta: str, *, limit: int = 64, sep: str = " · ") -> str:
    clean_name = (name or "").strip() or ("Sản phẩm" if sep not in meta else "Item")
    full = f"{clean_name}{sep}{meta}"
    if len(full) <= limit:
        return full
    max_name = limit - len(meta) - len(sep)
    if max_name < 10:
        return meta[:limit]
    short_name = clean_name[: max_name - 1].rstrip() + "…"
    return f"{short_name}{sep}{meta}"


def build_product_list_label(
    name: str,
    price: int,
    stock: int,
    *,
    requires_admin_contact: bool = False,
    warranty_type: str = "1d",
    warranty_custom: str | None = None,
    lang: str = "vi",
    flash_active: bool = False,
    usdt: UsdtContext | None = None,
) -> str:
    ctx = usdt or _empty_usdt()
    if ctx["enabled"] and ctx["rate"] > 0:
        price_txt = format_list_price_label(
            price,
            lang=lang,
            rate=ctx["rate"],
            discount_percent=ctx["discount_percent"],
            flash_active=flash_active,
        )
    else:
        price_txt = format_price(price)
        if flash_active:
            price_txt = f"⚡{price_txt}"

    clean_name = (name or "").strip() or ("Sản phẩm" if lang == "vi" else "Product")

    if requires_admin_contact:
        key = "product_list_admin"
        kwargs: dict[str, str | int] = {"price": price_txt}
    elif stock == 0:
        key = "product_list_out"
        kwargs = {"price": price_txt}
    else:
        key = "product_list_in_stock"
        kwargs = {"price": price_txt, "stock": stock}

    label = t(key, lang, name=clean_name, **kwargs)
    if len(label) <= 64:
        return label
    for max_name in range(len(clean_name), 10, -1):
        short = clean_name[:max_name]
        if max_name < len(clean_name):
            short = short.rstrip() + "…"
        label = t(key, lang, name=short, **kwargs)
        if len(label) <= 64:
            return label
    fallback = t(key, lang, name="…", **kwargs)
    meta = fallback.split(" · ", 1)[-1] if " · " in fallback else fallback
    return _fit_button_label(clean_name, meta)


def build_product_list_label_from_product(
    product: Product,
    stock: int,
    lang: str = "vi",
    *,
    usdt: UsdtContext | None = None,
) -> str:
    flash = is_flash_sale_active(product)
    return build_product_list_label(
        product.name,
        get_effective_unit_price(product),
        stock,
        requires_admin_contact=bool(product.requires_admin_contact),
        warranty_type=product.warranty_type or "1d",
        warranty_custom=product.warranty_custom,
        lang=lang,
        flash_active=flash,
        usdt=usdt,
    )
