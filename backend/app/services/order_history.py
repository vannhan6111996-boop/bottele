from __future__ import annotations

from zoneinfo import ZoneInfo

from app.core.i18n import format_price, t
from app.models import Order, User
from app.services.payments import format_delivery_message

VN_TZ = ZoneInfo("Asia/Ho_Chi_Minh")

STATUS_KEYS = {
    "pending": "status_pending",
    "paid": "status_paid",
    "delivered": "status_delivered",
    "expired": "status_expired",
    "canceled": "status_canceled",
}


def _fmt_vn(dt) -> str:
    if not dt:
        return ""
    if dt.tzinfo is None:
        from datetime import timezone

        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(VN_TZ).strftime("%d/%m/%Y %H:%M")


def _time_block(order: Order, lang: str) -> str:
    parts: list[str] = []
    if order.paid_at:
        parts.append(t("history_time_paid", lang, when=_fmt_vn(order.paid_at)))
    if order.delivered_at:
        parts.append(t("history_time_delivered", lang, when=_fmt_vn(order.delivered_at)))
    return "".join(parts)


def build_user_order_history_text(user: User, orders: list[Order], lang: str) -> str:
    if not orders:
        return t("history_empty", lang)

    lines: list[str] = []
    for order in orders:
        status_key = STATUS_KEYS.get(order.status.value, "status_pending")
        details_block = ""
        if order.status.value in ("paid", "delivered") and order.inventory_items:
            accounts = format_delivery_message(order)
            if accounts.strip():
                details_block = t("history_details", lang, details=accounts)

        amount = format_price(order.total_amount) if order.status.value != "pending" else "-"
        lines.append(
            t(
                "history_item",
                lang,
                code=order.code,
                telegram_id=user.telegram_id,
                product=order.product.name if order.product else "-",
                qty=order.quantity,
                amount=amount,
                status=t(status_key, lang),
                date=_fmt_vn(order.created_at),
                time_block=_time_block(order, lang),
                details_block=details_block,
            )
        )
    return f"{t('history_title', lang)}\n\n" + "\n\n".join(lines)
