import json

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.api.deps import get_current_admin, get_db
from app.api.schemas import (
    InventoryItemOut,
    PaginatedInventoryItems,
    InventoryUpload,
    InventoryWithdraw,
    InventoryWithdrawResponse,
)
from app.models import Admin, InventoryItem, InventoryStatus, Product
from app.services.delivery_format import format_withdraw_export, parse_inventory_content, parse_inventory_items
from app.services.inventory import get_stock_count, withdraw_inventory
from app.services.realtime import publish_invalidate
from app.services.stock_notify import schedule_restock_notify

router = APIRouter(prefix="/inventory", tags=["inventory"])


@router.get("", response_model=PaginatedInventoryItems)
async def list_inventory(
    product_id: int | None = Query(default=None),
    status: str | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=50, ge=1, le=200),
    session: AsyncSession = Depends(get_db),
    _: Admin = Depends(get_current_admin),
) -> PaginatedInventoryItems:
    base = select(InventoryItem)
    if product_id:
        base = base.where(InventoryItem.product_id == product_id)
    if status:
        base = base.where(InventoryItem.status == InventoryStatus(status))
    count_q = select(func.count()).select_from(InventoryItem)
    if product_id:
        count_q = count_q.where(InventoryItem.product_id == product_id)
    if status:
        count_q = count_q.where(InventoryItem.status == InventoryStatus(status))
    total = int((await session.execute(count_q)).scalar() or 0)
    offset = (page - 1) * limit
    result = await session.execute(
        base.options(selectinload(InventoryItem.product))
        .order_by(InventoryItem.id.desc())
        .offset(offset)
        .limit(limit)
    )
    items = list(result.scalars().all())
    return PaginatedInventoryItems(
        items=[
            InventoryItemOut(
                id=i.id,
                product_id=i.product_id,
                product_name=i.product.name if i.product else None,
                payload=i.payload,
                status=i.status.value,
                order_id=i.order_id,
                sold_at=i.sold_at,
            )
            for i in items
        ],
        total=total,
        page=page,
        limit=limit,
    )


@router.get("/stock-summary")
async def stock_summary(
    session: AsyncSession = Depends(get_db),
    _: Admin = Depends(get_current_admin),
) -> list[dict]:
    result = await session.execute(
        select(Product).where(Product.deleted_at.is_(None)).order_by(Product.sort_order, Product.id)
    )
    products = list(result.scalars().all())
    out = []
    for p in products:
        available = await get_stock_count(session, p.id)
        out.append(
            {
                "product_id": p.id,
                "product_name": p.name,
                "available": available,
                "delivery_format": p.delivery_format or "text",
            }
        )
    return out


@router.post("/upload")
async def upload_inventory(
    body: InventoryUpload,
    session: AsyncSession = Depends(get_db),
    _: Admin = Depends(get_current_admin),
) -> dict:
    result = await session.execute(select(Product).where(Product.id == body.product_id))
    product = result.scalar_one_or_none()
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")
    delivery_format = product.delivery_format or "text"
    raw = (body.content or "").strip()
    try:
        payloads: list[str] = []
        if body.items:
            payloads.extend(parse_inventory_items(body.items, delivery_format))
        if raw:
            payloads.extend(parse_inventory_content(raw, delivery_format))
    except (ValueError, json.JSONDecodeError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    if not payloads:
        raise HTTPException(status_code=400, detail="Không có mã hợp lệ để nhập")
    count = 0
    for payload in payloads:
        session.add(InventoryItem(product_id=body.product_id, payload=payload))
        count += 1
    await session.commit()
    if count > 0:
        schedule_restock_notify(body.product_id, count)
        await publish_invalidate("inventory", "products")
    return {"uploaded": count}


@router.post("/withdraw", response_model=InventoryWithdrawResponse)
async def withdraw_stock(
    body: InventoryWithdraw,
    session: AsyncSession = Depends(get_db),
    _: Admin = Depends(get_current_admin),
) -> InventoryWithdrawResponse:
    result = await session.execute(select(Product).where(Product.id == body.product_id))
    product = result.scalar_one_or_none()
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")
    if body.item_ids:
        withdrawn = await withdraw_inventory(session, body.product_id, item_ids=body.item_ids)
    else:
        withdrawn = await withdraw_inventory(session, body.product_id, quantity=body.quantity)
    if not withdrawn:
        raise HTTPException(status_code=400, detail="Không có tài khoản available để rút")
    payloads = [str(item["payload"]) for item in withdrawn]
    delivery_format = product.delivery_format or "text"
    export_content, export_filename = format_withdraw_export(
        payloads,
        delivery_format=delivery_format,
        product_name=product.name,
    )
    return InventoryWithdrawResponse(
        removed=len(withdrawn),
        product_id=product.id,
        product_name=product.name,
        delivery_format=delivery_format,
        export_content=export_content,
        export_filename=export_filename,
        items=withdrawn,
    )


@router.delete("/{item_id}")
async def delete_inventory_item(
    item_id: int,
    session: AsyncSession = Depends(get_db),
    _: Admin = Depends(get_current_admin),
) -> dict:
    result = await session.execute(select(InventoryItem).where(InventoryItem.id == item_id))
    item = result.scalar_one_or_none()
    if not item:
        raise HTTPException(status_code=404, detail="Item not found")
    if item.status == InventoryStatus.sold:
        raise HTTPException(status_code=400, detail="Cannot delete sold item")
    if item.status == InventoryStatus.reserved:
        raise HTTPException(status_code=400, detail="Cannot delete reserved item — hủy đơn trước")
    await session.delete(item)
    await session.commit()
    await publish_invalidate("inventory", "products")
    return {"ok": True}
