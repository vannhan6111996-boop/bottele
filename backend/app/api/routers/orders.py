from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from sqlalchemy import cast, func, or_, select, String
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload
import csv
import io

from app.api.deps import get_current_admin, get_db, require_full_admin
from app.api.schemas import OrderOut, PaginatedOrders
from app.services.telegram_delivery import notify_user_delivery
from app.core.i18n import t
from app.models import Admin, Order, OrderStatus, User
from app.services.audit import log_admin_action
from app.services.coupons import release_coupon_usage
from app.services.inventory import release_order_inventory
from app.services.payments import deliver_order, manual_mark_order_paid
from app.services.realtime import publish_invalidate
from app.services.telegram_notify import send_telegram_message
from app.services.warranty import format_warranty_label

router = APIRouter(prefix="/orders", tags=["orders"])


def _delivery_details(order: Order) -> str | None:
    if not order.inventory_items:
        return None
    lines = [item.payload for item in order.inventory_items if item.payload]
    return "\n".join(lines) if lines else None


def _order_out(order: Order) -> OrderOut:
    user = order.user
    product = order.product
    return OrderOut(
        id=order.id,
        code=order.code,
        user_id=order.user_id,
        telegram_id=user.telegram_id if user else None,
        username=user.username if user else None,
        product_id=order.product_id,
        product_name=product.name if product else None,
        product_description=(product.description or "") if product else None,
        product_warranty=(
            format_warranty_label(product.warranty_type, product.warranty_custom, "vi")
            if product
            else None
        ),
        quantity=order.quantity,
        subtotal_amount=order.subtotal_amount or order.total_amount,
        flash_discount_amount=order.flash_discount_amount or 0,
        discount_amount=order.discount_amount or 0,
        flash_sale_applied=bool(order.flash_sale_applied),
        coupon_code=order.coupon_code,
        total_amount=order.total_amount,
        delivery_details=_delivery_details(order),
        status=order.status.value,
        expires_at=order.expires_at,
        paid_at=order.paid_at,
        delivered_at=order.delivered_at,
        created_at=order.created_at,
    )


async def _load_order(session: AsyncSession, order_id: int) -> Order | None:
    result = await session.execute(
        select(Order)
        .options(
            selectinload(Order.product),
            selectinload(Order.user),
            selectinload(Order.inventory_items),
        )
        .where(Order.id == order_id)
    )
    return result.scalar_one_or_none()


@router.get("", response_model=PaginatedOrders)
async def list_orders(
    status: str | None = Query(default=None),
    q: str | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=50, ge=1, le=200),
    session: AsyncSession = Depends(get_db),
    _: Admin = Depends(get_current_admin),
) -> PaginatedOrders:
    base = select(Order).options(
        selectinload(Order.product),
        selectinload(Order.user),
        selectinload(Order.inventory_items),
    )
    count_q = select(func.count()).select_from(Order)

    if status:
        base = base.where(Order.status == OrderStatus(status))
        count_q = count_q.where(Order.status == OrderStatus(status))
    if q:
        term = f"%{q.strip()}%"
        base = base.join(User, Order.user_id == User.id).where(
            or_(Order.code.ilike(term), User.username.ilike(term), cast(User.telegram_id, String).ilike(term))
        )
        count_q = count_q.join(User, Order.user_id == User.id).where(
            or_(Order.code.ilike(term), User.username.ilike(term), cast(User.telegram_id, String).ilike(term))
        )

    total = int((await session.execute(count_q)).scalar() or 0)
    offset = (page - 1) * limit
    result = await session.execute(base.order_by(Order.created_at.desc()).offset(offset).limit(limit))
    items = [_order_out(o) for o in result.scalars().all()]
    return PaginatedOrders(items=items, total=total, page=page, limit=limit)


@router.get("/export.csv")
async def export_orders_csv(
    status: str | None = Query(default=None),
    session: AsyncSession = Depends(get_db),
    admin: Admin = Depends(get_current_admin),
) -> StreamingResponse:
    query = (
        select(Order)
        .options(selectinload(Order.product), selectinload(Order.user))
        .order_by(Order.created_at.desc())
        .limit(5000)
    )
    if status:
        query = query.where(Order.status == OrderStatus(status))
    result = await session.execute(query)
    orders = list(result.scalars().all())

    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["code", "telegram_id", "username", "product", "qty", "amount", "status", "created_at", "paid_at", "delivered_at"])
    for o in orders:
        writer.writerow([
            o.code,
            o.user.telegram_id if o.user else "",
            o.user.username if o.user else "",
            o.product.name if o.product else "",
            o.quantity,
            o.total_amount,
            o.status.value,
            o.created_at.isoformat() if o.created_at else "",
            o.paid_at.isoformat() if o.paid_at else "",
            o.delivered_at.isoformat() if o.delivered_at else "",
        ])

    await log_admin_action(session, admin.username, "orders.export", f"count={len(orders)}", commit=True)
    buf.seek(0)
    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=orders.csv"},
    )


@router.get("/{order_id}", response_model=OrderOut)
async def get_order(
    order_id: int,
    session: AsyncSession = Depends(get_db),
    _: Admin = Depends(get_current_admin),
) -> OrderOut:
    order = await _load_order(session, order_id)
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")
    return _order_out(order)


@router.post("/{order_id}/mark-paid")
async def mark_order_paid_manual(
    order_id: int,
    session: AsyncSession = Depends(get_db),
    admin: Admin = Depends(require_full_admin),
) -> dict:
    order = await _load_order(session, order_id)
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")
    if order.status not in (OrderStatus.pending, OrderStatus.expired):
        raise HTTPException(status_code=400, detail="Order cannot be marked paid")

    from app.services.inventory import prepare_expired_order_for_payment

    if not await prepare_expired_order_for_payment(session, order):
        raise HTTPException(status_code=400, detail="Not enough stock to fulfill expired order")

    ok = await manual_mark_order_paid(session, order, admin.username)
    if not ok:
        raise HTTPException(status_code=400, detail="Cannot mark paid")

    delivered = await deliver_order(session, order_id)
    if not delivered:
        raise HTTPException(status_code=400, detail="Payment recorded but delivery failed")

    full_order = await _load_order(session, order_id)
    if full_order and full_order.user:
        await notify_user_delivery(full_order)

    await log_admin_action(session, admin.username, "order.mark_paid", order.code, commit=True)
    return {"ok": True, "status": full_order.status.value if full_order else "delivered"}


@router.post("/{order_id}/redeliver")
async def redeliver_order(
    order_id: int,
    session: AsyncSession = Depends(get_db),
    admin: Admin = Depends(require_full_admin),
) -> dict:
    order = await _load_order(session, order_id)
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")
    if order.status not in (OrderStatus.paid, OrderStatus.delivered):
        raise HTTPException(status_code=400, detail="Cannot deliver order")

    if order.status == OrderStatus.paid:
        order = await deliver_order(session, order_id)
        if not order:
            raise HTTPException(status_code=400, detail="Cannot deliver order")

    full_order = await _load_order(session, order_id)
    if full_order:
        await notify_user_delivery(full_order, redeliver=True)
    await log_admin_action(session, admin.username, "order.redeliver", full_order.code if full_order else str(order_id))
    return {"ok": True, "status": full_order.status.value if full_order else order.status.value}


@router.post("/{order_id}/cancel")
async def cancel_order(
    order_id: int,
    session: AsyncSession = Depends(get_db),
    admin: Admin = Depends(require_full_admin),
) -> dict:
    result = await session.execute(
        select(Order).options(selectinload(Order.user)).where(Order.id == order_id)
    )
    order = result.scalar_one_or_none()
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")
    if order.status not in (OrderStatus.pending, OrderStatus.paid):
        raise HTTPException(status_code=400, detail="Cannot cancel order")

    code = order.code
    order.status = OrderStatus.canceled
    await release_coupon_usage(session, order)
    await release_order_inventory(session, order.id)
    await session.commit()

    if order.user:
        lang = order.user.language or "vi"
        await send_telegram_message(order.user.telegram_id, t("order_canceled", lang, code=code))

    await log_admin_action(session, admin.username, "order.cancel", code, commit=True)
    await publish_invalidate("orders", "stats", "inventory")
    return {"ok": True}
