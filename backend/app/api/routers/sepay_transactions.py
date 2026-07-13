from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.api.deps import get_current_admin, get_db
from app.api.schemas import PaginatedSepayTransactions, SepayTransactionOut
from app.models import Admin, Order, SepayTransaction

router = APIRouter(prefix="/sepay-transactions", tags=["sepay-transactions"])


def _txn_out(txn: SepayTransaction) -> SepayTransactionOut:
    order = txn.order
    amount_mismatch = False
    if order and txn.amount != order.total_amount:
        amount_mismatch = True
    return SepayTransactionOut(
        id=txn.id,
        sepay_id=txn.sepay_id,
        order_id=txn.order_id,
        order_code=order.code if order else None,
        expected_amount=order.total_amount if order else None,
        amount=txn.amount,
        amount_mismatch=amount_mismatch,
        gateway=txn.gateway,
        content=txn.content,
        created_at=txn.created_at,
    )


@router.get("", response_model=PaginatedSepayTransactions)
async def list_sepay_transactions(
    unmatched: bool | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=50, ge=1, le=200),
    session: AsyncSession = Depends(get_db),
    _: Admin = Depends(get_current_admin),
) -> PaginatedSepayTransactions:
    base = select(SepayTransaction).options(selectinload(SepayTransaction.order))
    count_q = select(func.count()).select_from(SepayTransaction)

    if unmatched:
        base = base.where(SepayTransaction.order_id.is_(None))
        count_q = count_q.where(SepayTransaction.order_id.is_(None))

    total = int((await session.execute(count_q)).scalar() or 0)
    offset = (page - 1) * limit
    result = await session.execute(base.order_by(SepayTransaction.created_at.desc()).offset(offset).limit(limit))
    items = [_txn_out(t) for t in result.scalars().all()]
    return PaginatedSepayTransactions(items=items, total=total, page=page, limit=limit)
