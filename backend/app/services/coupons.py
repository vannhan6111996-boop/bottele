from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Coupon, Order, OrderStatus
from app.services.pricing import calculate_order_amounts


class CouponError(Exception):
    def __init__(self, key: str, **kwargs: str | int):
        self.key = key
        self.kwargs = kwargs
        super().__init__(key)


def normalize_coupon_code(code: str) -> str:
    return (code or "").strip().upper()


async def get_coupon_by_code(session: AsyncSession, code: str) -> Coupon | None:
    normalized = normalize_coupon_code(code)
    if not normalized:
        return None
    result = await session.execute(select(Coupon).where(Coupon.code == normalized))
    return result.scalar_one_or_none()


async def _active_usage_count(session: AsyncSession, coupon_id: int) -> int:
    result = await session.execute(
        select(func.count())
        .select_from(Order)
        .where(
            Order.coupon_id == coupon_id,
            Order.status.in_([OrderStatus.pending, OrderStatus.paid, OrderStatus.delivered]),
        )
    )
    return int(result.scalar() or 0)


async def _user_usage_count(session: AsyncSession, coupon_id: int, user_id: int) -> int:
    result = await session.execute(
        select(func.count())
        .select_from(Order)
        .where(
            Order.coupon_id == coupon_id,
            Order.user_id == user_id,
            Order.status.in_([OrderStatus.pending, OrderStatus.paid, OrderStatus.delivered]),
        )
    )
    return int(result.scalar() or 0)


async def validate_coupon(
    session: AsyncSession,
    *,
    code: str,
    user_id: int,
    product_id: int,
    quantity: int,
    unit_price: int,
) -> Coupon:
    coupon = await get_coupon_by_code(session, code)
    if not coupon or not coupon.is_active:
        raise CouponError("coupon_invalid")

    now = datetime.now(timezone.utc)
    if coupon.valid_from and now < coupon.valid_from:
        raise CouponError("coupon_not_started")
    if coupon.valid_until and now > coupon.valid_until:
        raise CouponError("coupon_expired")

    if coupon.product_id is not None and coupon.product_id != product_id:
        raise CouponError("coupon_product")

    subtotal = unit_price * quantity
    if subtotal < coupon.min_order_amount:
        raise CouponError("coupon_min_amount", min=coupon.min_order_amount)

    _, discount, total = calculate_order_amounts(subtotal, coupon)
    if discount <= 0 or total <= 0:
        raise CouponError("coupon_no_effect")

    active = await _active_usage_count(session, coupon.id)
    if coupon.usage_limit is not None and active >= coupon.usage_limit:
        raise CouponError("coupon_limit")

    if coupon.per_user_limit is not None:
        user_used = await _user_usage_count(session, coupon.id, user_id)
        if user_used >= coupon.per_user_limit:
            raise CouponError("coupon_user_limit")

    return coupon


async def reserve_coupon_usage(session: AsyncSession, coupon: Coupon) -> None:
    coupon.used_count += 1


async def release_coupon_usage(session: AsyncSession, order: Order) -> None:
    if not order.coupon_id:
        return
    result = await session.execute(select(Coupon).where(Coupon.id == order.coupon_id))
    coupon = result.scalar_one_or_none()
    if coupon and coupon.used_count > 0:
        coupon.used_count -= 1
