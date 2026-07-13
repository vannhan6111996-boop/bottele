from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.api.deps import get_current_admin, get_db
from app.api.schemas import CouponCreate, CouponOut, CouponUpdate, PaginatedCoupons
from app.models import Admin, Coupon, Product
from app.services.audit import log_admin_action
from app.services.coupons import normalize_coupon_code
from app.services.realtime import publish_invalidate

router = APIRouter(prefix="/coupons", tags=["coupons"])


def _coupon_out(coupon: Coupon) -> CouponOut:
    return CouponOut(
        id=coupon.id,
        code=coupon.code,
        discount_type=coupon.discount_type,
        discount_value=coupon.discount_value,
        min_order_amount=coupon.min_order_amount,
        max_discount=coupon.max_discount,
        usage_limit=coupon.usage_limit,
        used_count=coupon.used_count,
        per_user_limit=coupon.per_user_limit,
        product_id=coupon.product_id,
        product_name=coupon.product.name if coupon.product else None,
        is_active=coupon.is_active,
        valid_from=coupon.valid_from,
        valid_until=coupon.valid_until,
        created_at=coupon.created_at,
    )


@router.get("", response_model=PaginatedCoupons)
async def list_coupons(
    q: str | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=50, ge=1, le=200),
    session: AsyncSession = Depends(get_db),
    _: Admin = Depends(get_current_admin),
) -> PaginatedCoupons:
    base = select(Coupon).options(selectinload(Coupon.product))
    count_q = select(func.count()).select_from(Coupon)
    if q:
        term = f"%{q.strip()}%"
        filt = Coupon.code.ilike(term)
        base = base.where(filt)
        count_q = count_q.where(filt)
    total = int((await session.execute(count_q)).scalar() or 0)
    offset = (page - 1) * limit
    result = await session.execute(base.order_by(Coupon.id.desc()).offset(offset).limit(limit))
    coupons = list(result.scalars().all())
    return PaginatedCoupons(items=[_coupon_out(c) for c in coupons], total=total, page=page, limit=limit)


@router.post("", response_model=CouponOut)
async def create_coupon(
    body: CouponCreate,
    session: AsyncSession = Depends(get_db),
    admin: Admin = Depends(get_current_admin),
) -> CouponOut:
    code = normalize_coupon_code(body.code)
    existing = await session.execute(select(Coupon).where(Coupon.code == code))
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=400, detail="Mã đã tồn tại")
    if body.product_id is not None:
        product = await session.get(Product, body.product_id)
        if not product:
            raise HTTPException(status_code=404, detail="Không tìm thấy sản phẩm")
    if body.discount_type == "percent" and body.discount_value > 100:
        raise HTTPException(status_code=400, detail="Giảm % tối đa 100")
    coupon = Coupon(
        code=code,
        discount_type=body.discount_type,
        discount_value=body.discount_value,
        min_order_amount=body.min_order_amount,
        max_discount=body.max_discount,
        usage_limit=body.usage_limit,
        per_user_limit=body.per_user_limit,
        product_id=body.product_id,
        is_active=body.is_active,
        valid_from=body.valid_from,
        valid_until=body.valid_until,
    )
    session.add(coupon)
    await session.commit()
    await session.refresh(coupon, attribute_names=["product"])
    await log_admin_action(session, admin.username, "coupon.create", code, commit=True)
    await publish_invalidate("coupons")
    return _coupon_out(coupon)


@router.put("/{coupon_id}", response_model=CouponOut)
async def update_coupon(
    coupon_id: int,
    body: CouponUpdate,
    session: AsyncSession = Depends(get_db),
    admin: Admin = Depends(get_current_admin),
) -> CouponOut:
    result = await session.execute(
        select(Coupon).options(selectinload(Coupon.product)).where(Coupon.id == coupon_id)
    )
    coupon = result.scalar_one_or_none()
    if not coupon:
        raise HTTPException(status_code=404, detail="Không tìm thấy mã giảm giá")
    data = body.model_dump(exclude_unset=True)
    if "code" in data:
        data["code"] = normalize_coupon_code(data["code"])
        dup = await session.execute(
            select(Coupon).where(Coupon.code == data["code"], Coupon.id != coupon_id)
        )
        if dup.scalar_one_or_none():
            raise HTTPException(status_code=400, detail="Mã đã tồn tại")
    if data.get("product_id") is not None:
        product = await session.get(Product, data["product_id"])
        if not product:
            raise HTTPException(status_code=404, detail="Không tìm thấy sản phẩm")
    discount_type = data.get("discount_type", coupon.discount_type)
    discount_value = data.get("discount_value", coupon.discount_value)
    if discount_type == "percent" and discount_value > 100:
        raise HTTPException(status_code=400, detail="Giảm % tối đa 100")
    for key, value in data.items():
        setattr(coupon, key, value)
    await session.commit()
    await session.refresh(coupon, attribute_names=["product"])
    await log_admin_action(session, admin.username, "coupon.update", coupon.code, commit=True)
    await publish_invalidate("coupons")
    return _coupon_out(coupon)


@router.delete("/{coupon_id}")
async def delete_coupon(
    coupon_id: int,
    session: AsyncSession = Depends(get_db),
    admin: Admin = Depends(get_current_admin),
) -> dict:
    result = await session.execute(select(Coupon).where(Coupon.id == coupon_id))
    coupon = result.scalar_one_or_none()
    if not coupon:
        raise HTTPException(status_code=404, detail="Không tìm thấy mã giảm giá")
    code = coupon.code
    coupon.is_active = False
    await session.commit()
    await log_admin_action(session, admin.username, "coupon.deactivate", code, commit=True)
    await publish_invalidate("coupons")
    return {"ok": True}
