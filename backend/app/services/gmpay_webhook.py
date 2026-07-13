from __future__ import annotations

import json
import logging
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.config import settings
from app.models import GmpayTransaction, Order, OrderStatus
from app.services.gmpay import GMPAY_STATUS_PAID, verify_signature
from app.services.inventory import get_order_by_code, prepare_expired_order_for_payment
from app.services.payments import deliver_order, mark_order_paid_gmpay

logger = logging.getLogger(__name__)


def parse_gmpay_callback(payload: dict[str, Any]) -> dict[str, Any]:
    trade_id = str(payload.get("trade_id") or "").strip()
    order_id = str(payload.get("order_id") or "").strip().upper()
    status = int(payload.get("status") or 0)
    if not trade_id:
        raise ValueError("missing trade_id")
    if not order_id:
        raise ValueError("missing order_id")
    return {
        "trade_id": trade_id,
        "order_id": order_id,
        "status": status,
        "amount": payload.get("amount"),
        "actual_amount": payload.get("actual_amount"),
        "token": payload.get("token"),
        "network": payload.get("network"),
        "block_transaction_id": payload.get("block_transaction_id"),
        "raw": payload,
    }


async def process_gmpay_webhook(session: AsyncSession, payload: dict[str, Any]) -> dict[str, Any]:
    secret = (settings.gmpay_secret or "").strip()
    if not secret or not verify_signature(payload, secret):
        raise ValueError("invalid signature")

    data = parse_gmpay_callback(payload)
    if data["status"] != GMPAY_STATUS_PAID:
        return {"success": True, "reason": "not_paid"}

    trade_id = data["trade_id"]
    existing = await session.execute(select(GmpayTransaction).where(GmpayTransaction.trade_id == trade_id))
    if existing.scalar_one_or_none():
        return {"success": True, "reason": "duplicate"}

    order = await get_order_by_code(session, data["order_id"])
    if not order:
        txn = GmpayTransaction(
            trade_id=trade_id,
            order_id=None,
            network=str(data.get("network") or ""),
            token=str(data.get("token") or ""),
            amount_vnd=0,
            crypto_amount=str(data.get("actual_amount") or ""),
            content=f"ORDER_NOT_FOUND:{data['order_id']}",
            raw_json=json.dumps(payload, ensure_ascii=False),
        )
        session.add(txn)
        await session.commit()
        logger.warning("GMPay %s: order not found %s", trade_id, data["order_id"])
        return {"success": True, "reason": "order_not_found"}

    if order.status == OrderStatus.delivered:
        return {"success": True, "reason": "already_delivered"}

    if order.status == OrderStatus.canceled:
        logger.warning("GMPay %s: order %s canceled", trade_id, order.code)
        return {"success": True, "reason": "order_canceled"}

    if order.status == OrderStatus.expired:
        ok = await prepare_expired_order_for_payment(session, order)
        if not ok:
            txn = GmpayTransaction(
                trade_id=trade_id,
                order_id=order.id,
                network=str(data.get("network") or ""),
                token=str(data.get("token") or ""),
                amount_vnd=order.total_amount,
                crypto_amount=str(data.get("actual_amount") or ""),
                content=f"EXPIRED_NO_STOCK:{order.code}",
                raw_json=json.dumps(payload, ensure_ascii=False),
            )
            session.add(txn)
            await session.commit()
            return {"success": True, "reason": "expired_no_stock"}

    paid = False
    if order.status in (OrderStatus.pending, OrderStatus.expired):
        paid = await mark_order_paid_gmpay(session, order, data, payload)
    elif order.status == OrderStatus.paid:
        paid = True

    if not paid:
        logger.error("GMPay %s: could not mark paid for %s status=%s", trade_id, order.code, order.status)
        return {"success": True, "reason": "mark_paid_failed"}

    delivered = await deliver_order(session, order.id)
    if not delivered:
        logger.error("GMPay %s: deliver failed for %s", trade_id, order.code)
        return {"success": True, "reason": "deliver_failed"}

    result = await session.execute(
        select(Order)
        .options(
            selectinload(Order.product),
            selectinload(Order.user),
            selectinload(Order.inventory_items),
        )
        .where(Order.id == order.id)
    )
    full_order = result.scalar_one()
    logger.info("GMPay %s: delivered order %s", trade_id, order.code)
    return {"success": True, "reason": "delivered", "order": full_order}
