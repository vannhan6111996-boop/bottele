from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import cast, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.api.deps import get_current_admin, get_db
from app.api.schemas import CustomerDetailOut, CustomerOut, OrderOut, PaginatedCustomers
from app.models import Admin, Order, User
from app.services.realtime import publish_invalidate

router = APIRouter(prefix="/customers", tags=["customers"])


def _order_brief(order: Order) -> OrderOut:
    user = order.user
    product = order.product
    details = None
    if order.inventory_items:
        lines = [i.payload for i in order.inventory_items if i.payload]
        details = "\n".join(lines) if lines else None
    return OrderOut(
        id=order.id,
        code=order.code,
        user_id=order.user_id,
        telegram_id=user.telegram_id if user else None,
        username=user.username if user else None,
        product_id=order.product_id,
        product_name=product.name if product else None,
        product_description=(product.description or "") if product else None,
        quantity=order.quantity,
        subtotal_amount=order.subtotal_amount or order.total_amount,
        flash_discount_amount=order.flash_discount_amount or 0,
        discount_amount=order.discount_amount or 0,
        flash_sale_applied=bool(order.flash_sale_applied),
        coupon_code=order.coupon_code,
        total_amount=order.total_amount,
        delivery_details=details,
        status=order.status.value,
        expires_at=order.expires_at,
        paid_at=order.paid_at,
        delivered_at=order.delivered_at,
        created_at=order.created_at,
    )


@router.get("", response_model=PaginatedCustomers)
async def list_customers(
    q: str | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=50, ge=1, le=200),
    session: AsyncSession = Depends(get_db),
    _: Admin = Depends(get_current_admin),
) -> PaginatedCustomers:
    base = select(User)
    count_q = select(func.count()).select_from(User)
    if q:
        term = f"%{q.strip()}%"
        filt = or_(
            User.username.ilike(term),
            cast(User.telegram_id, str).ilike(term),
        )
        base = base.where(filt)
        count_q = count_q.where(filt)

    total = int((await session.execute(count_q)).scalar() or 0)
    offset = (page - 1) * limit
    result = await session.execute(base.order_by(User.created_at.desc()).offset(offset).limit(limit))
    items = list(result.scalars().all())
    return PaginatedCustomers(items=items, total=total, page=page, limit=limit)


@router.get("/{user_id}", response_model=CustomerDetailOut)
async def get_customer(
    user_id: int,
    session: AsyncSession = Depends(get_db),
    _: Admin = Depends(get_current_admin),
) -> CustomerDetailOut:
    result = await session.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    orders_result = await session.execute(
        select(Order)
        .options(
            selectinload(Order.product),
            selectinload(Order.user),
            selectinload(Order.inventory_items),
        )
        .where(Order.user_id == user_id)
        .order_by(Order.created_at.desc())
        .limit(50)
    )
    orders = [_order_brief(o) for o in orders_result.scalars().all()]
    return CustomerDetailOut(
        id=user.id,
        telegram_id=user.telegram_id,
        username=user.username,
        first_name=user.first_name,
        language=user.language,
        is_blocked=user.is_blocked,
        total_spent=user.total_spent,
        created_at=user.created_at,
        last_seen=user.last_seen,
        orders=orders,
    )


@router.post("/{user_id}/block")
async def block_customer(
    user_id: int,
    session: AsyncSession = Depends(get_db),
    _: Admin = Depends(get_current_admin),
) -> dict:
    result = await session.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    user.is_blocked = True
    await session.commit()
    await publish_invalidate("customers")
    return {"ok": True}


@router.post("/{user_id}/unblock")
async def unblock_customer(
    user_id: int,
    session: AsyncSession = Depends(get_db),
    _: Admin = Depends(get_current_admin),
) -> dict:
    result = await session.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    user.is_blocked = False
    await session.commit()
    await publish_invalidate("customers")
    return {"ok": True}
