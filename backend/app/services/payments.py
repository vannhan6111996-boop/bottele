from __future__ import annotations

import json
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models import GmpayTransaction, InventoryStatus, Order, OrderStatus, SepayTransaction, User
from app.services.realtime import publish_invalidate


async def manual_mark_order_paid(session: AsyncSession, order: Order, admin_username: str) -> bool:
    if order.status not in (OrderStatus.pending, OrderStatus.expired):
        return False

    manual_sepay_id = 2_000_000_000 + order.id
    existing = await session.execute(select(SepayTransaction).where(SepayTransaction.sepay_id == manual_sepay_id))
    if existing.scalar_one_or_none():
        manual_sepay_id = 2_100_000_000 + order.id

    txn = SepayTransaction(
        sepay_id=manual_sepay_id,
        order_id=order.id,
        gateway="manual",
        amount=order.total_amount,
        content=f"manual:{admin_username}",
        raw_json=json.dumps({"manual": True, "admin": admin_username}, ensure_ascii=False),
    )
    session.add(txn)
    order.status = OrderStatus.paid
    order.paid_at = datetime.now(timezone.utc)
    await session.commit()
    await publish_invalidate("sepay")
    return True


async def mark_order_paid(session: AsyncSession, order: Order, sepay_payload: dict) -> bool:
    if order.status in (OrderStatus.delivered, OrderStatus.paid):
        return False

    sepay_id = int(sepay_payload.get("id") or sepay_payload.get("sepay_id") or 0)
    if not sepay_id:
        return False
    existing = await session.execute(select(SepayTransaction).where(SepayTransaction.sepay_id == sepay_id))
    if existing.scalar_one_or_none():
        return False

    txn = SepayTransaction(
        sepay_id=sepay_id,
        order_id=order.id,
        gateway=sepay_payload.get("gateway"),
        amount=int(sepay_payload.get("transferAmount", 0)),
        content=sepay_payload.get("content", ""),
        raw_json=json.dumps(sepay_payload, ensure_ascii=False),
    )
    session.add(txn)

    order.status = OrderStatus.paid
    order.paid_at = datetime.now(timezone.utc)
    await session.commit()
    await publish_invalidate("sepay")
    return True


async def mark_order_paid_gmpay(
    session: AsyncSession,
    order: Order,
    data: dict,
    payload: dict,
) -> bool:
    if order.status in (OrderStatus.delivered, OrderStatus.paid):
        return False

    trade_id = str(data.get("trade_id") or "").strip()
    if not trade_id:
        return False
    existing = await session.execute(select(GmpayTransaction).where(GmpayTransaction.trade_id == trade_id))
    if existing.scalar_one_or_none():
        return False

    txn = GmpayTransaction(
        trade_id=trade_id,
        order_id=order.id,
        network=str(data.get("network") or ""),
        token=str(data.get("token") or ""),
        amount_vnd=order.total_amount,
        crypto_amount=str(data.get("actual_amount") or ""),
        content=f"gmpay:{order.code}",
        raw_json=json.dumps(payload, ensure_ascii=False),
    )
    session.add(txn)
    order.payment_method = "gmpay"
    order.gmpay_trade_id = trade_id
    order.status = OrderStatus.paid
    order.paid_at = datetime.now(timezone.utc)
    await session.commit()
    await publish_invalidate("orders")
    return True


async def deliver_order(session: AsyncSession, order_id: int) -> Order | None:
    result = await session.execute(
        select(Order)
        .options(
            selectinload(Order.product),
            selectinload(Order.user),
            selectinload(Order.inventory_items),
        )
        .where(Order.id == order_id)
    )
    order = result.scalar_one_or_none()
    if not order:
        return None
    if order.status == OrderStatus.delivered:
        return order
    if order.status not in (OrderStatus.paid, OrderStatus.pending, OrderStatus.expired):
        return None

    now = datetime.now(timezone.utc)
    for item in order.inventory_items:
        if item.status in (InventoryStatus.reserved, InventoryStatus.available):
            item.status = InventoryStatus.sold
            item.sold_at = now

    from app.services.flash_sale import record_flash_sale_units

    await record_flash_sale_units(session, order)

    order.status = OrderStatus.delivered
    order.delivered_at = now

    user_result = await session.execute(select(User).where(User.id == order.user_id))
    user = user_result.scalar_one()
    user.total_spent += order.total_amount

    await session.commit()
    await session.refresh(order)
    await publish_invalidate("orders", "stats", "inventory", "customers")
    return order


def format_delivery_message(order: Order) -> str:
    from app.services.delivery_format import format_text_delivery_message, is_json_file_product

    product = order.product
    if product and is_json_file_product(product):
        return ""
    return format_text_delivery_message(order)
