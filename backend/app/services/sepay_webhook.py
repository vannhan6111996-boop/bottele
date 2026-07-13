from __future__ import annotations

import json
import logging
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.config import settings
from app.models import Order, OrderStatus, SepayTransaction
from app.services.inventory import get_order_by_code, prepare_expired_order_for_payment
from app.services.payments import deliver_order, mark_order_paid
from app.services.sepay_utils import extract_order_code

logger = logging.getLogger(__name__)


def sepay_key_looks_like_url() -> bool:
    key = (settings.sepay_api_key or "").strip().lower()
    return key.startswith("http://") or key.startswith("https://")


def verify_sepay_auth(authorization: str | None) -> bool:
    key = (settings.sepay_api_key or "").strip()
    if not key:
        return True
    if sepay_key_looks_like_url():
        logger.error(
            "SEPAY_API_KEY trong .env đang là URL webhook — phải là API Key từ SePay. "
            "Tạm bỏ qua xác thực để webhook vẫn nhận được."
        )
        return True
    if not authorization:
        return False
    expected = f"apikey {key}".strip().lower()
    received = authorization.strip().lower()
    if received == expected:
        return True
    if received == key.lower():
        return True
    return False


def normalize_sepay_payload(raw: dict[str, Any]) -> dict[str, Any]:
    merged = dict(raw)
    for key in ("data", "transaction", "transfer", "payload"):
        nested = raw.get(key)
        if isinstance(nested, dict):
            merged = {**merged, **nested}
    return merged


def parse_webhook_payload(raw: dict[str, Any]) -> dict[str, Any]:
    raw = normalize_sepay_payload(raw)
    transfer = raw.get("transferAmount") or raw.get("transfer_amount") or raw.get("amount") or 0
    if isinstance(transfer, str):
        transfer = int(float(transfer.replace(",", "").strip() or "0"))
    else:
        transfer = int(transfer)

    content = raw.get("content") or raw.get("description") or ""
    code = raw.get("code")
    if code is not None:
        code = str(code).strip().upper() or None

    transfer_type = (raw.get("transferType") or raw.get("transfer_type") or "in").lower()

    txn_id = raw.get("id") or raw.get("sepay_id") or raw.get("transaction_id")
    if txn_id is None:
        raise ValueError("missing transaction id")

    return {
        "id": int(txn_id),
        "gateway": raw.get("gateway"),
        "transferAmount": transfer,
        "content": str(content),
        "code": code,
        "transferType": transfer_type,
        "raw": raw,
    }


def _payload_for_mark_paid(data: dict[str, Any], original: dict[str, Any]) -> dict[str, Any]:
    out = dict(original)
    out["id"] = data["id"]
    out["transferAmount"] = data["transferAmount"]
    out["gateway"] = data.get("gateway")
    out["content"] = data.get("content", "")
    return out


def resolve_order_code(data: dict[str, Any]) -> str | None:
    if data.get("code"):
        return str(data["code"]).upper()
    return extract_order_code(data.get("content") or "")


async def process_sepay_webhook(session: AsyncSession, payload: dict[str, Any]) -> dict[str, Any]:
    data = parse_webhook_payload(payload)
    sepay_id = data["id"]

    if data["transferType"] not in ("in", ""):
        return {"success": True, "reason": "outgoing_transfer"}

    existing = await session.execute(select(SepayTransaction).where(SepayTransaction.sepay_id == sepay_id))
    if existing.scalar_one_or_none():
        return {"success": True, "reason": "duplicate"}

    order_code = resolve_order_code(data)
    if not order_code:
        txn = SepayTransaction(
            sepay_id=sepay_id,
            order_id=None,
            gateway=data.get("gateway"),
            amount=data["transferAmount"],
            content=data["content"],
            raw_json=json.dumps(payload, ensure_ascii=False),
        )
        session.add(txn)
        await session.commit()
        logger.warning("SePay #%s: no order code in content=%r", sepay_id, data["content"][:120])
        return {"success": True, "reason": "no_order_code"}

    order = await get_order_by_code(session, order_code)
    if not order:
        txn = SepayTransaction(
            sepay_id=sepay_id,
            order_id=None,
            gateway=data.get("gateway"),
            amount=data["transferAmount"],
            content=data["content"],
            raw_json=json.dumps(payload, ensure_ascii=False),
        )
        session.add(txn)
        await session.commit()
        logger.warning("SePay #%s: order not found for code %s", sepay_id, order_code)
        return {"success": True, "reason": "order_not_found"}

    if order.status == OrderStatus.delivered:
        return {"success": True, "reason": "already_delivered"}

    if order.status == OrderStatus.canceled:
        logger.warning("SePay #%s: order %s canceled", sepay_id, order_code)
        return {"success": True, "reason": "order_canceled"}

    amount = data["transferAmount"]
    if amount != order.total_amount:
        txn = SepayTransaction(
            sepay_id=sepay_id,
            order_id=order.id,
            gateway=data.get("gateway"),
            amount=amount,
            content=f"MISMATCH:{data['content']}",
            raw_json=json.dumps(payload, ensure_ascii=False),
        )
        session.add(txn)
        await session.commit()
        logger.warning(
            "SePay #%s: amount mismatch order=%s expected=%s got=%s",
            sepay_id,
            order_code,
            order.total_amount,
            amount,
        )
        return {"success": True, "reason": "amount_mismatch"}

    if order.status == OrderStatus.expired:
        ok = await prepare_expired_order_for_payment(session, order)
        if not ok:
            txn = SepayTransaction(
                sepay_id=sepay_id,
                order_id=order.id,
                gateway=data.get("gateway"),
                amount=amount,
                content=f"EXPIRED_NO_STOCK:{data['content']}",
                raw_json=json.dumps(payload, ensure_ascii=False),
            )
            session.add(txn)
            await session.commit()
            return {"success": True, "reason": "expired_no_stock"}

    paid = False
    if order.status in (OrderStatus.pending, OrderStatus.expired):
        paid = await mark_order_paid(session, order, _payload_for_mark_paid(data, payload))
    elif order.status == OrderStatus.paid:
        paid = True

    if not paid:
        logger.error("SePay #%s: could not mark paid for %s status=%s", sepay_id, order_code, order.status)
        return {"success": True, "reason": "mark_paid_failed"}

    delivered = await deliver_order(session, order.id)
    if not delivered:
        logger.error("SePay #%s: deliver failed for %s", sepay_id, order_code)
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
    logger.info("SePay #%s: delivered order %s", sepay_id, order_code)
    return {"success": True, "reason": "delivered", "order": full_order}
