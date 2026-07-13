from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import delete, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_admin, get_db
from app.api.schemas import (
    PaginatedProducts,
    ProductCreate,
    ProductOut,
    ProductPreviewRequest,
    ProductPreviewResponse,
    ProductReorderRequest,
    ProductUpdate,
)
from app.models import Admin, InventoryItem, InventoryStatus, Order, Product
from app.services.inventory import get_reserved_stock_count, get_sold_count, get_stock_count
from app.services.flash_sale import (
    flash_slots_remaining,
    get_effective_unit_price,
    get_pending_flash_units,
    is_flash_sale_active,
)
from app.services.product_preview import (
    build_product_detail_from_product,
    build_product_list_label_from_product,
    build_quantity_prompt,
)
from app.services.flash_sale_notify import (
    flash_sale_config_changed,
    has_flash_sale_config,
    schedule_flash_sale_notify,
    snapshot_product,
)
from app.services.realtime import publish_invalidate
from app.services.warranty import WARRANTY_PRESETS

router = APIRouter(prefix="/products", tags=["products"])


def _validate_sale_fields(price: int, sale_price: int | None) -> None:
    if sale_price is not None and sale_price >= price:
        raise HTTPException(status_code=400, detail="Giá flash sale phải nhỏ hơn giá gốc")


async def _product_out(session: AsyncSession, p: Product, stock: int, sold: int) -> ProductOut:
    pending = await get_pending_flash_units(session, p.id)
    flash = is_flash_sale_active(p, pending_units=pending)
    return ProductOut(
        id=p.id,
        name=p.name,
        description=p.description,
        price=p.price,
        warranty_type=p.warranty_type or "1d",
        warranty_custom=p.warranty_custom or "",
        usage_guide=p.usage_guide or "",
        requires_admin_contact=bool(p.requires_admin_contact),
        delivery_format=p.delivery_format or "text",
        is_active=p.is_active,
        sort_order=p.sort_order,
        sale_price=p.sale_price,
        sale_starts_at=p.sale_starts_at,
        sale_ends_at=p.sale_ends_at,
        sale_quantity_limit=p.sale_quantity_limit,
        sale_quantity_sold=int(p.sale_quantity_sold or 0),
        flash_slots_remaining=flash_slots_remaining(p, pending_units=pending),
        flash_sale_active=flash,
        effective_price=get_effective_unit_price(p, pending_units=pending),
        stock=stock,
        sold=sold,
    )


@router.get("/warranty-options")
async def warranty_options(_: Admin = Depends(get_current_admin)) -> list[dict]:
    return [
        {"value": key, "label_vi": val["vi"], "label_en": val["en"]}
        for key, val in WARRANTY_PRESETS.items()
    ]


@router.post("/preview", response_model=ProductPreviewResponse)
async def preview_product(
    body: ProductPreviewRequest,
    session: AsyncSession = Depends(get_db),
    _: Admin = Depends(get_current_admin),
) -> ProductPreviewResponse:
    stock = body.preview_stock
    preview_product = Product(
        name=body.name or "Sản phẩm",
        description=body.description,
        price=body.price,
        warranty_type=body.warranty_type,
        warranty_custom=body.warranty_custom or "",
        usage_guide=body.usage_guide or "",
        requires_admin_contact=body.requires_admin_contact,
        sale_price=body.sale_price,
        sale_starts_at=body.sale_starts_at,
        sale_ends_at=body.sale_ends_at,
        sale_quantity_limit=body.sale_quantity_limit,
        sale_quantity_sold=0,
    )
    from app.services.usdt_pricing import get_usdt_pricing_context

    usdt = await get_usdt_pricing_context(session)
    detail = build_product_detail_from_product(
        preview_product, stock=stock, sold=body.preview_sold, lang=body.lang, usdt=usdt
    )
    max_qty = max(1, stock) if stock > 0 else 1
    return ProductPreviewResponse(
        detail_html=detail,
        quantity_prompt=build_quantity_prompt(
            max_qty, body.lang, requires_admin_contact=body.requires_admin_contact
        )
        if stock > 0
        else "",
        list_label=build_product_list_label_from_product(preview_product, stock, body.lang, usdt=usdt),
    )


@router.get("", response_model=PaginatedProducts)
async def list_products(
    q: str | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=50, ge=1, le=200),
    session: AsyncSession = Depends(get_db),
    _: Admin = Depends(get_current_admin),
) -> PaginatedProducts:
    not_deleted = Product.deleted_at.is_(None)
    base = select(Product).where(not_deleted)
    count_q = select(func.count()).select_from(Product).where(not_deleted)
    if q:
        term = f"%{q.strip()}%"
        filt = or_(Product.name.ilike(term), Product.description.ilike(term))
        base = base.where(filt)
        count_q = count_q.where(filt)

    total = int((await session.execute(count_q)).scalar() or 0)
    offset = (page - 1) * limit
    result = await session.execute(base.order_by(Product.sort_order, Product.id).offset(offset).limit(limit))
    products = list(result.scalars().all())
    out = []
    for p in products:
        stock = await get_stock_count(session, p.id)
        sold = await get_sold_count(session, p.id)
        out.append(await _product_out(session, p, stock, sold))
    return PaginatedProducts(items=out, total=total, page=page, limit=limit)


@router.post("/reorder")
async def reorder_products(
    body: ProductReorderRequest,
    session: AsyncSession = Depends(get_db),
    _: Admin = Depends(get_current_admin),
) -> dict:
    seen: set[int] = set()
    for idx, product_id in enumerate(body.product_ids):
        if product_id in seen:
            raise HTTPException(status_code=400, detail="Trùng ID sản phẩm")
        seen.add(product_id)
        result = await session.execute(
            select(Product).where(Product.id == product_id, Product.deleted_at.is_(None))
        )
        product = result.scalar_one_or_none()
        if not product:
            raise HTTPException(status_code=404, detail=f"Không tìm thấy sản phẩm #{product_id}")
        product.sort_order = idx
    await session.commit()
    await publish_invalidate("products")
    return {"ok": True}


@router.post("", response_model=ProductOut)
async def create_product(
    body: ProductCreate,
    session: AsyncSession = Depends(get_db),
    _: Admin = Depends(get_current_admin),
) -> ProductOut:
    _validate_sale_fields(body.price, body.sale_price)
    product = Product(**body.model_dump())
    session.add(product)
    await session.commit()
    await session.refresh(product)
    await publish_invalidate("products")
    if has_flash_sale_config(product) and product.is_active:
        schedule_flash_sale_notify(product.id)
    return await _product_out(session, product, 0, 0)


@router.post("/{product_id}/duplicate", response_model=ProductOut)
async def duplicate_product(
    product_id: int,
    session: AsyncSession = Depends(get_db),
    _: Admin = Depends(get_current_admin),
) -> ProductOut:
    result = await session.execute(select(Product).where(Product.id == product_id))
    source = result.scalar_one_or_none()
    if not source:
        raise HTTPException(status_code=404, detail="Product not found")

    copy = Product(
        name=f"{source.name} (bản sao)",
        description=source.description,
        price=source.price,
        warranty_type=source.warranty_type,
        warranty_custom=source.warranty_custom,
        usage_guide=source.usage_guide,
        requires_admin_contact=source.requires_admin_contact,
        delivery_format=source.delivery_format or "text",
        is_active=False,
        sort_order=source.sort_order + 1,
        sale_price=source.sale_price,
        sale_starts_at=source.sale_starts_at,
        sale_ends_at=source.sale_ends_at,
        sale_quantity_limit=source.sale_quantity_limit,
        sale_quantity_sold=0,
    )
    session.add(copy)
    await session.commit()
    await session.refresh(copy)
    await publish_invalidate("products")
    return await _product_out(session, copy, 0, 0)


@router.put("/{product_id}", response_model=ProductOut)
async def update_product(
    product_id: int,
    body: ProductUpdate,
    session: AsyncSession = Depends(get_db),
    _: Admin = Depends(get_current_admin),
) -> ProductOut:
    result = await session.execute(select(Product).where(Product.id == product_id))
    product = result.scalar_one_or_none()
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")
    before = snapshot_product(product)
    data = body.model_dump(exclude_unset=True)
    next_price = data.get("price", product.price)
    next_sale = data.get("sale_price", product.sale_price)
    _validate_sale_fields(next_price, next_sale)
    for key, value in data.items():
        setattr(product, key, value)
    if not has_flash_sale_config(product):
        product.sale_quantity_limit = None
        product.sale_quantity_sold = 0
    if flash_sale_config_changed(before, product):
        product.sale_quantity_sold = 0
    await session.commit()
    await session.refresh(product)
    await publish_invalidate("products")
    if flash_sale_config_changed(before, product):
        schedule_flash_sale_notify(product.id)
    stock = await get_stock_count(session, product.id)
    sold = await get_sold_count(session, product.id)
    return await _product_out(session, product, stock, sold)


@router.delete("/{product_id}")
async def delete_product(
    product_id: int,
    session: AsyncSession = Depends(get_db),
    _: Admin = Depends(get_current_admin),
) -> dict:
    result = await session.execute(
        select(Product).where(Product.id == product_id, Product.deleted_at.is_(None))
    )
    product = result.scalar_one_or_none()
    if not product:
        raise HTTPException(status_code=404, detail="Không tìm thấy sản phẩm")

    order_count = int(
        (await session.execute(select(func.count()).select_from(Order).where(Order.product_id == product_id))).scalar()
        or 0
    )
    available_stock = await get_stock_count(session, product_id)
    reserved_stock = await get_reserved_stock_count(session, product_id)
    if available_stock > 0:
        raise HTTPException(
            status_code=400,
            detail=(
                f"Còn {available_stock} mã chưa bán trong kho. "
                "Vào Kho hàng → rút hoặc xóa mã trước khi xóa sản phẩm."
            ),
        )
    if reserved_stock > 0:
        raise HTTPException(
            status_code=400,
            detail=(
                f"Còn {reserved_stock} mã đang giữ cho đơn chờ thanh toán. "
                "Hủy hoặc hoàn tất các đơn đó trước."
            ),
        )

    if order_count > 0:
        product.is_active = False
        product.deleted_at = datetime.now(timezone.utc)
        await session.commit()
        await publish_invalidate("products", "inventory")
        return {
            "ok": True,
            "archived": True,
            "message": f"Đã ẩn sản phẩm (còn {order_count} đơn hàng liên quan).",
        }

    await session.execute(delete(InventoryItem).where(InventoryItem.product_id == product_id))
    await session.delete(product)
    await session.commit()
    await publish_invalidate("products", "inventory")
    return {"ok": True, "archived": False, "message": "Đã xóa sản phẩm."}
