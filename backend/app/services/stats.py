from __future__ import annotations

from datetime import datetime, timedelta, timezone

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Order, OrderStatus, Product, User


async def get_dashboard_stats(session: AsyncSession) -> dict:
    now = datetime.now(timezone.utc)
    today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    week_start = today_start - timedelta(days=today_start.weekday())
    month_start = today_start.replace(day=1)

    async def revenue_since(since: datetime) -> int:
        result = await session.execute(
            select(func.coalesce(func.sum(Order.total_amount), 0)).where(
                Order.status == OrderStatus.delivered,
                Order.delivered_at >= since,
            )
        )
        return int(result.scalar() or 0)

    total_orders = await session.execute(select(func.count()).select_from(Order))
    delivered_orders = await session.execute(
        select(func.count()).select_from(Order).where(Order.status == OrderStatus.delivered)
    )
    pending_orders = await session.execute(
        select(func.count()).select_from(Order).where(Order.status == OrderStatus.pending)
    )
    total_users = await session.execute(select(func.count()).select_from(User))
    total_revenue = await session.execute(
        select(func.coalesce(func.sum(Order.total_amount), 0)).where(Order.status == OrderStatus.delivered)
    )

    top_products_result = await session.execute(
        select(Product.name, func.count(Order.id).label("cnt"), func.sum(Order.total_amount).label("rev"))
        .join(Order, Order.product_id == Product.id)
        .where(Order.status == OrderStatus.delivered)
        .group_by(Product.id)
        .order_by(func.sum(Order.total_amount).desc())
        .limit(5)
    )
    top_products = [
        {"name": row.name, "orders": int(row.cnt), "revenue": int(row.rev or 0)}
        for row in top_products_result.all()
    ]

    chart_result = await session.execute(
        select(func.date(Order.delivered_at).label("day"), func.sum(Order.total_amount).label("rev"))
        .where(Order.status == OrderStatus.delivered, Order.delivered_at >= now - timedelta(days=30))
        .group_by(func.date(Order.delivered_at))
        .order_by(func.date(Order.delivered_at))
    )
    rev_by_day: dict = {}
    for row in chart_result.all():
        if row.day:
            rev_by_day[row.day] = int(row.rev or 0)

    chart_days: list[dict] = []
    for i in range(29, -1, -1):
        day = (today_start - timedelta(days=i)).date()
        chart_days.append({"date": day.strftime("%d/%m"), "revenue": rev_by_day.get(day, 0)})

    return {
        "revenue_today": await revenue_since(today_start),
        "revenue_week": await revenue_since(week_start),
        "revenue_month": await revenue_since(month_start),
        "total_revenue": int(total_revenue.scalar() or 0),
        "total_orders": int(total_orders.scalar() or 0),
        "delivered_orders": int(delivered_orders.scalar() or 0),
        "pending_orders": int(pending_orders.scalar() or 0),
        "total_users": int(total_users.scalar() or 0),
        "top_products": top_products,
        "revenue_chart": chart_days,
    }
