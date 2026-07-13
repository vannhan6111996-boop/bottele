from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.i18n import format_price, t
from app.models import Coupon


def _coupon_discount_label(coupon: Coupon, lang: str) -> str:
    if coupon.discount_type == "fixed":
        return format_price(coupon.discount_value)
    return f"{coupon.discount_value}%"


async def build_coupon_promo_lines(session: AsyncSession, lang: str) -> list[str]:
    now = datetime.now(timezone.utc)
    result = await session.execute(select(Coupon).where(Coupon.is_active.is_(True)).order_by(Coupon.id))
    lines: list[str] = []
    for coupon in result.scalars().all():
        if coupon.valid_from and coupon.valid_from > now:
            continue
        if coupon.valid_until and coupon.valid_until < now:
            continue
        if coupon.usage_limit is None:
            continue
        remaining = coupon.usage_limit - coupon.used_count
        if remaining <= 0:
            continue
        lines.append(
            t(
                "start_coupon_promo",
                lang,
                code=coupon.code,
                discount=_coupon_discount_label(coupon, lang),
                remaining=remaining,
            )
        )
    return lines
