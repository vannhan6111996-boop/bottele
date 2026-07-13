from __future__ import annotations

from app.models import Coupon


def calculate_discount(subtotal: int, coupon: Coupon | None) -> int:
    if not coupon or subtotal <= 0:
        return 0
    if coupon.discount_type == "fixed":
        return min(subtotal, max(0, coupon.discount_value))
    percent = max(0, min(100, coupon.discount_value))
    raw = subtotal * percent // 100
    if coupon.max_discount is not None:
        return min(raw, coupon.max_discount)
    return raw


def calculate_order_amounts(subtotal: int, coupon: Coupon | None) -> tuple[int, int, int]:
    discount = calculate_discount(subtotal, coupon)
    total = max(0, subtotal - discount)
    return subtotal, discount, total


def calculate_full_order(
    list_unit_price: int,
    quantity: int,
    *,
    sale_unit_price: int,
    flash_qty: int | None = None,
    coupon: Coupon | None = None,
) -> tuple[int, int, int, int, bool, int, int]:
    qty = max(0, quantity)
    if flash_qty is None:
        flash_units = qty if sale_unit_price < list_unit_price else 0
    else:
        flash_units = max(0, min(qty, flash_qty))
    regular_units = qty - flash_units
    list_subtotal = list_unit_price * qty
    sale_subtotal = sale_unit_price * flash_units + list_unit_price * regular_units
    flash_discount = max(0, list_subtotal - sale_subtotal)
    _, coupon_discount, total = calculate_order_amounts(sale_subtotal, coupon)
    return (
        list_subtotal,
        flash_discount,
        coupon_discount,
        total,
        flash_units > 0,
        flash_units,
        regular_units,
    )
