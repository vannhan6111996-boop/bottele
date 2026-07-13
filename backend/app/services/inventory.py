from __future__ import annotations

import secrets
import string
from datetime import datetime, timedelta, timezone
from urllib.parse import quote

from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.config import settings
from app.services.realtime import publish_invalidate
from app.services.settings_service import get_order_expire_minutes
from app.core.redis_client import get_redis
from app.models import Coupon, InventoryItem, InventoryStatus, Order, OrderStatus, Product, User
from app.services.coupons import reserve_coupon_usage, validate_coupon
from app.services.flash_sale import resolve_flash_order


def generate_order_code() -> str:
    suffix = "".join(secrets.choice(string.ascii_uppercase + string.digits) for _ in range(6))
    code = f"{settings.order_code_prefix}{suffix}"
    return code[:19]


def build_qr_url(amount: int, order_code: str) -> str:
    params = (
        f"acc={quote(settings.bank_account)}"
        f"&bank={quote(settings.bank_code)}"
        f"&amount={amount}"
        f"&des={quote(order_code)}"
        f"&template=compact"
    )
    return f"https://qr.sepay.vn/img?{params}"


async def get_or_create_user(
    session: AsyncSession,
    telegram_id: int,
    username: str | None = None,
    first_name: str | None = None,
) -> User:
    result = await session.execute(select(User).where(User.telegram_id == telegram_id))
    user = result.scalar_one_or_none()
    if user:
        user.username = username
        user.first_name = first_name
        user.last_seen = datetime.now(timezone.utc)
        await session.commit()
        await session.refresh(user)
        return user
    user = User(
        telegram_id=telegram_id,
        username=username,
        first_name=first_name,
        language="vi",
        language_confirmed=True,
    )
    session.add(user)
    await session.commit()
    await session.refresh(user)
    return user


async def get_stock_count(session: AsyncSession, product_id: int) -> int:
    result = await session.execute(
        select(func.count())
        .select_from(InventoryItem)
        .where(InventoryItem.product_id == product_id, InventoryItem.status == InventoryStatus.available)
    )
    return int(result.scalar() or 0)


async def get_reserved_stock_count(session: AsyncSession, product_id: int) -> int:
    result = await session.execute(
        select(func.count())
        .select_from(InventoryItem)
        .where(InventoryItem.product_id == product_id, InventoryItem.status == InventoryStatus.reserved)
    )
    return int(result.scalar() or 0)


async def get_sold_count(session: AsyncSession, product_id: int) -> int:
    result = await session.execute(
        select(func.count())
        .select_from(InventoryItem)
        .where(InventoryItem.product_id == product_id, InventoryItem.status == InventoryStatus.sold)
    )
    return int(result.scalar() or 0)


async def withdraw_inventory(
    session: AsyncSession,
    product_id: int,
    quantity: int | None = None,
    item_ids: list[int] | None = None,
) -> list[dict[str, int | str]]:
    """Remove available items from stock (not sold/reserved). Returns withdrawn item details."""
    if item_ids:
        result = await session.execute(
            select(InventoryItem).where(
                InventoryItem.id.in_(item_ids),
                InventoryItem.product_id == product_id,
                InventoryItem.status == InventoryStatus.available,
            )
        )
        items = list(result.scalars().all())
    else:
        qty = quantity or 0
        if qty < 1:
            return []
        result = await session.execute(
            select(InventoryItem)
            .where(
                InventoryItem.product_id == product_id,
                InventoryItem.status == InventoryStatus.available,
            )
            .order_by(InventoryItem.id.asc())
            .limit(qty)
        )
        items = list(result.scalars().all())

    withdrawn = [{"id": item.id, "payload": item.payload} for item in items]
    for item in items:
        await session.delete(item)
    if items:
        await session.commit()
        await publish_invalidate("inventory", "products")
    return withdrawn


async def list_active_products(
    session: AsyncSession,
    page: int = 0,
    per_page: int | None = 8,
) -> tuple[list[tuple[Product, int]], int]:
    result = await session.execute(
        select(Product)
        .where(Product.is_active.is_(True), Product.deleted_at.is_(None))
        .order_by(Product.sort_order, Product.id)
    )
    products = list(result.scalars().all())
    enriched: list[tuple[Product, int]] = []
    for p in products:
        stock = await get_stock_count(session, p.id)
        enriched.append((p, stock))
    total = len(enriched)
    if per_page is None:
        return enriched, total
    start = page * per_page
    return enriched[start : start + per_page], total


async def reserve_inventory(session: AsyncSession, product_id: int, quantity: int, order_id: int) -> bool:
    redis = await get_redis()
    lock_key = f"lock:product:{product_id}"
    acquired = await redis.set(lock_key, "1", nx=True, ex=30)
    if not acquired:
        return False
    try:
        result = await session.execute(
            select(InventoryItem)
            .where(
                InventoryItem.product_id == product_id,
                InventoryItem.status == InventoryStatus.available,
            )
            .limit(quantity)
            .with_for_update()
        )
        items = list(result.scalars().all())
        if len(items) < quantity:
            return False
        for item in items:
            item.status = InventoryStatus.reserved
            item.order_id = order_id
        await session.commit()
        return True
    finally:
        await redis.delete(lock_key)


async def release_order_inventory(session: AsyncSession, order_id: int) -> None:
    await session.execute(
        update(InventoryItem)
        .where(InventoryItem.order_id == order_id, InventoryItem.status == InventoryStatus.reserved)
        .values(status=InventoryStatus.available, order_id=None)
    )
    await session.commit()


async def create_pending_order(
    session: AsyncSession,
    user: User,
    product: Product,
    quantity: int,
    coupon: Coupon | None = None,
) -> Order | None:
    stock = await get_stock_count(session, product.id)
    if stock < quantity:
        return None

    locked = await session.execute(
        select(Product).where(Product.id == product.id).with_for_update()
    )
    product = locked.scalar_one()

    pricing = await resolve_flash_order(session, product, quantity)
    if coupon is not None:
        coupon = await validate_coupon(
            session,
            code=coupon.code,
            user_id=user.id,
            product_id=product.id,
            quantity=quantity,
            unit_price=pricing["avg_unit"],
        )
        pricing = await resolve_flash_order(session, product, quantity, coupon=coupon)

    code = generate_order_code()
    while True:
        existing = await session.execute(select(Order).where(Order.code == code))
        if not existing.scalar_one_or_none():
            break
        code = generate_order_code()

    subtotal = pricing["subtotal"]
    flash_discount = pricing["flash_discount"]
    coupon_discount = pricing["coupon_discount"]
    total = pricing["total"]
    flash_applied = pricing["flash_applied"]
    flash_units = pricing["flash_qty"]
    expire_mins = await get_order_expire_minutes(session)
    expires = datetime.now(timezone.utc) + timedelta(minutes=expire_mins)
    order = Order(
        code=code,
        user_id=user.id,
        product_id=product.id,
        quantity=quantity,
        subtotal_amount=subtotal,
        flash_discount_amount=flash_discount,
        discount_amount=coupon_discount,
        flash_sale_applied=flash_applied,
        flash_sale_units=flash_units,
        total_amount=total,
        coupon_id=coupon.id if coupon else None,
        coupon_code=coupon.code if coupon else None,
        status=OrderStatus.pending,
        qr_content=code,
        expires_at=expires,
    )
    session.add(order)
    await session.flush()

    reserved = await reserve_inventory(session, product.id, quantity, order.id)
    if not reserved:
        await session.rollback()
        return None

    if coupon is not None:
        await reserve_coupon_usage(session, coupon)

    await session.commit()
    await session.refresh(order)
    await publish_invalidate("orders", "stats", "inventory")
    return order


async def prepare_expired_order_for_payment(session: AsyncSession, order: Order) -> bool:
    if order.status != OrderStatus.expired:
        return True
    reserved = await reserve_inventory(session, order.product_id, order.quantity, order.id)
    if not reserved:
        return False
    order.status = OrderStatus.pending
    await session.commit()
    return True


async def get_order_by_code(session: AsyncSession, code: str) -> Order | None:
    result = await session.execute(
        select(Order)
        .options(selectinload(Order.product), selectinload(Order.user), selectinload(Order.inventory_items))
        .where(Order.code == code)
    )
    return result.scalar_one_or_none()


async def expire_pending_orders(session: AsyncSession) -> list[Order]:
    now = datetime.now(timezone.utc)
    result = await session.execute(
        select(Order).where(Order.status == OrderStatus.pending, Order.expires_at <= now)
    )
    orders = list(result.scalars().all())
    from app.services.coupons import release_coupon_usage

    for order in orders:
        order.status = OrderStatus.expired
        await release_coupon_usage(session, order)
        await release_order_inventory(session, order.id)
    if orders:
        await session.commit()
        await publish_invalidate("orders", "inventory", "stats")
    return orders
