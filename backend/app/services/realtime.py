from __future__ import annotations

import json
import logging
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.core.redis_client import get_redis
from app.models import Order

logger = logging.getLogger(__name__)

CHANNEL = "admin_realtime"


async def publish_event(payload: dict[str, Any]) -> None:
    try:
        redis = await get_redis()
        await redis.publish(CHANNEL, json.dumps(payload, ensure_ascii=False))
    except Exception as exc:
        logger.warning("Failed to publish realtime event: %s", exc)


async def publish_invalidate(*scopes: str) -> None:
    for scope in scopes:
        await publish_event({"type": "invalidate", "scope": scope})


async def publish_sale_event(order: Order) -> None:
    product_name = order.product.name if order.product else "—"
    customer = "—"
    if order.user:
        customer = order.user.username or order.user.first_name or str(order.user.telegram_id)
    await publish_event(
        {
            "type": "sale",
            "order_id": order.id,
            "code": order.code,
            "product_name": product_name,
            "amount": order.total_amount,
            "quantity": order.quantity,
            "customer": customer,
        }
    )
    await publish_invalidate("orders", "stats", "sepay")


async def publish_sale_event_by_id(order_id: int) -> None:
    from app.core.db import async_session

    async with async_session() as session:
        result = await session.execute(
            select(Order)
            .options(selectinload(Order.product), selectinload(Order.user))
            .where(Order.id == order_id)
        )
        order = result.scalar_one_or_none()
        if order:
            await publish_sale_event(order)
