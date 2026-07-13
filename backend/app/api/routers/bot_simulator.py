from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.api.deps import get_current_admin, get_db
from app.core.config import settings
from app.models import Admin, Order, OrderStatus, Product, User
from app.services.inventory import build_qr_url, get_sold_count, get_stock_count
from app.services.settings_service import get_all_settings, get_order_expire_minutes, get_shop_display_name

router = APIRouter(prefix="/bot-simulator", tags=["bot-simulator"])


@router.get("/context")
async def simulator_context(
    session: AsyncSession = Depends(get_db),
    _: Admin = Depends(get_current_admin),
) -> dict:
    cfg = await get_all_settings(session)

    products_result = await session.execute(
        select(Product)
        .where(Product.is_active.is_(True), Product.deleted_at.is_(None))
        .order_by(Product.sort_order, Product.id)
    )
    products = []
    for p in products_result.scalars().all():
        stock = await get_stock_count(session, p.id)
        sold = await get_sold_count(session, p.id)
        products.append(
            {
                "id": p.id,
                "name": p.name,
                "description": p.description or "",
                "price": p.price,
                "stock": stock,
                "sold": sold,
                "warranty_type": p.warranty_type or "1d",
                "warranty_custom": p.warranty_custom or "",
                "is_active": p.is_active,
                "requires_admin_contact": bool(p.requires_admin_contact),
            }
        )

    user_result = await session.execute(
        select(User).order_by(User.total_spent.desc()).limit(1)
    )
    sample_user = user_result.scalar_one_or_none()
    if sample_user:
        profile = {
            "telegram_id": sample_user.telegram_id,
            "username": sample_user.username or "khach_hang",
            "first_name": sample_user.first_name or "Khách mẫu",
            "language": sample_user.language or "vi",
            "total_spent": sample_user.total_spent,
            "joined": sample_user.created_at.strftime("%d/%m/%Y") if sample_user.created_at else "-",
        }
    else:
        profile = {
            "telegram_id": 100000001,
            "username": "preview_user",
            "first_name": "Khách xem trước",
            "language": "vi",
            "total_spent": 0,
            "joined": "-",
        }

    orders_result = await session.execute(
        select(Order)
        .options(
            selectinload(Order.product),
            selectinload(Order.user),
            selectinload(Order.inventory_items),
        )
        .order_by(Order.created_at.desc())
        .limit(8)
    )
    preview_orders = []
    status_vi = {
        "pending": "Chờ thanh toán",
        "paid": "Đã thanh toán",
        "delivered": "Đã giao",
        "expired": "Hết hạn",
        "canceled": "Đã hủy",
    }
    for o in orders_result.scalars().all():
        details = "\n".join(i.payload for i in o.inventory_items if i.payload) if o.inventory_items else ""
        preview_orders.append(
            {
                "code": o.code,
                "telegram_id": o.user.telegram_id if o.user else None,
                "product_name": o.product.name if o.product else "-",
                "quantity": o.quantity,
                "total_amount": o.total_amount,
                "status": o.status.value,
                "status_label": status_vi.get(o.status.value, o.status.value),
                "date": o.created_at.strftime("%d/%m/%Y %H:%M") if o.created_at else "",
                "delivery_details": details,
                "product_description": (o.product.description or "") if o.product else "",
            }
        )

    return {
        "support_content": cfg.get("support_content", ""),
        "welcome_extra": cfg.get("welcome_extra", ""),
        "admin_telegram": cfg.get("admin_telegram", ""),
        "shop_display_name": await get_shop_display_name(session),
        "order_expire_minutes": await get_order_expire_minutes(session),
        "profile": profile,
        "preview_orders": preview_orders,
        "products": products,
    }


@router.get("/qr")
async def payment_qr(
    amount: int = Query(gt=0),
    code: str = Query(min_length=4, max_length=19),
    _: Admin = Depends(get_current_admin),
) -> dict:
    return {"url": build_qr_url(amount, code.upper())}
