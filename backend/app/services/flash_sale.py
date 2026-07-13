from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.i18n import format_price
from app.models import Order, OrderStatus, Product


def is_flash_sale_window_active(product: Product, now: datetime | None = None) -> bool:
    sale_price = product.sale_price
    if sale_price is None or sale_price <= 0 or sale_price >= product.price:
        return False
    current = now or datetime.now(timezone.utc)
    if product.sale_starts_at and current < product.sale_starts_at:
        return False
    if product.sale_ends_at and current > product.sale_ends_at:
        return False
    return True


def get_sale_quantity_limit(product: Product) -> int | None:
    limit = getattr(product, "sale_quantity_limit", None)
    if limit is None or limit <= 0:
        return None
    return int(limit)


def flash_slots_remaining(product: Product, *, pending_units: int = 0) -> int | None:
    """None = không giới hạn lượt."""
    limit = get_sale_quantity_limit(product)
    if limit is None:
        return None
    sold = int(getattr(product, "sale_quantity_sold", 0) or 0)
    return max(0, limit - sold - pending_units)


def is_flash_sale_active(
    product: Product,
    now: datetime | None = None,
    *,
    pending_units: int = 0,
) -> bool:
    if not is_flash_sale_window_active(product, now):
        return False
    remaining = flash_slots_remaining(product, pending_units=pending_units)
    if remaining is not None and remaining <= 0:
        return False
    return True


def allocate_flash_units(
    product: Product,
    quantity: int,
    *,
    pending_units: int = 0,
) -> tuple[int, int]:
    """Trả về (số acc giá flash, số acc giá gốc)."""
    qty = max(0, quantity)
    if qty == 0 or not is_flash_sale_window_active(product):
        return 0, qty
    sale_price = product.sale_price
    if sale_price is None or sale_price <= 0 or sale_price >= product.price:
        return 0, qty
    remaining = flash_slots_remaining(product, pending_units=pending_units)
    if remaining is None:
        return qty, 0
    flash_qty = min(qty, remaining)
    return flash_qty, qty - flash_qty


def get_effective_unit_price(
    product: Product,
    now: datetime | None = None,
    *,
    pending_units: int = 0,
) -> int:
    if is_flash_sale_active(product, now, pending_units=pending_units):
        return int(product.sale_price or product.price)
    return product.price


async def get_pending_flash_units(
    session: AsyncSession,
    product_id: int,
    *,
    exclude_order_id: int | None = None,
) -> int:
    query = (
        select(func.coalesce(func.sum(Order.flash_sale_units), 0))
        .where(
            Order.product_id == product_id,
            Order.status == OrderStatus.pending,
            Order.flash_sale_units > 0,
        )
    )
    if exclude_order_id is not None:
        query = query.where(Order.id != exclude_order_id)
    result = await session.execute(query)
    return int(result.scalar() or 0)


def format_flash_price_html(list_price: int, sale_price: int, lang: str = "vi") -> str:
    from app.core.i18n import t

    if sale_price < list_price:
        return t(
            "product_detail_price_flash",
            lang,
            list_price=format_price(list_price),
            sale_price=format_price(sale_price),
        )
    return t("product_detail_price", lang, price=format_price(list_price))


def format_flash_slots_line(product: Product, lang: str = "vi", *, pending_units: int = 0) -> str:
    from app.core.i18n import t

    limit = get_sale_quantity_limit(product)
    if limit is None or not is_flash_sale_window_active(product):
        return ""
    remaining = flash_slots_remaining(product, pending_units=pending_units)
    if remaining is None:
        return ""
    return t("product_flash_slots", lang, remaining=remaining, limit=limit)


def format_order_flash_lines(
    lang: str,
    *,
    flash_discount: int,
    flash_qty: int,
    regular_qty: int,
    flash_window_active: bool = False,
    flash_limit: int | None = None,
) -> str:
    from app.core.i18n import t

    lines: list[str] = []
    if flash_discount > 0:
        lines.append(t("order_flash_line", lang, discount=format_price(flash_discount)))
    if regular_qty > 0 and flash_qty > 0:
        lines.append(
            t(
                "order_flash_partial",
                lang,
                flash_qty=flash_qty,
                regular_qty=regular_qty,
                qty=flash_qty + regular_qty,
            )
        )
    elif (
        regular_qty > 0
        and flash_qty == 0
        and flash_discount == 0
        and flash_window_active
        and flash_limit is not None
    ):
        lines.append(t("order_flash_exhausted", lang, regular_qty=regular_qty, qty=regular_qty))
    return "".join(lines)


async def resolve_flash_order(
    session: AsyncSession,
    product: Product,
    quantity: int,
    coupon=None,
    *,
    exclude_order_id: int | None = None,
) -> dict:
    from app.services.pricing import calculate_full_order

    pending = await get_pending_flash_units(session, product.id, exclude_order_id=exclude_order_id)
    flash_qty, regular_qty = allocate_flash_units(product, quantity, pending_units=pending)
    sale_unit = int(product.sale_price or product.price) if flash_qty > 0 else product.price

    subtotal, flash_discount, coupon_discount, total, flash_applied, flash_units, regular_units = (
        calculate_full_order(
            product.price,
            quantity,
            sale_unit_price=sale_unit,
            flash_qty=flash_qty,
            coupon=coupon,
        )
    )
    payable = subtotal - flash_discount
    avg_unit = payable // quantity if quantity else product.price

    return {
        "pending_units": pending,
        "flash_qty": flash_units,
        "regular_qty": regular_units,
        "sale_unit": sale_unit,
        "avg_unit": avg_unit,
        "subtotal": subtotal,
        "flash_discount": flash_discount,
        "coupon_discount": coupon_discount,
        "total": total,
        "flash_applied": flash_applied,
        "flash_window_active": is_flash_sale_window_active(product),
        "flash_limit": get_sale_quantity_limit(product),
    }


async def record_flash_sale_units(session: AsyncSession, order: Order) -> None:
    units = int(getattr(order, "flash_sale_units", 0) or 0)
    if units <= 0 or not order.product_id:
        return
    result = await session.execute(
        select(Product).where(Product.id == order.product_id).with_for_update()
    )
    product = result.scalar_one_or_none()
    if product:
        product.sale_quantity_sold = int(getattr(product, "sale_quantity_sold", 0) or 0) + units
