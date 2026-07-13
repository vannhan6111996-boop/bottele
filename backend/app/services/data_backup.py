from __future__ import annotations

import base64
import enum
import logging
import os
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import delete, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models import (
    Coupon,
    AbuseLog,
    Admin,
    AdminAuditLog,
    Broadcast,
    BroadcastStatus,
    GroupPostCampaign,
    InventoryItem,
    InventoryStatus,
    Order,
    OrderStatus,
    PostedGroupMessage,
    Product,
    SepayTransaction,
    Setting,
    User,
)
from app.services.realtime import publish_invalidate
from app.services.settings_service import invalidate_antiflood_cache

logger = logging.getLogger(__name__)

BACKUP_VERSION = 1
BACKUP_CONFIRM = "REPLACE_ALL_DATA"

TABLE_MODELS: list[tuple[str, type]] = [
    ("users", User),
    ("products", Product),
    ("settings", Setting),
    ("admins", Admin),
    ("coupons", Coupon),
    ("orders", Order),
    ("inventory_items", InventoryItem),
    ("sepay_transactions", SepayTransaction),
    ("broadcasts", Broadcast),
    ("abuse_logs", AbuseLog),
    ("group_post_campaigns", GroupPostCampaign),
    ("posted_group_messages", PostedGroupMessage),
    ("admin_audit_logs", AdminAuditLog),
]

ENUM_FIELDS: dict[str, dict[str, type[enum.Enum]]] = {
    "inventory_items": {"status": InventoryStatus},
    "orders": {"status": OrderStatus},
    "broadcasts": {"status": BroadcastStatus},
}

DELETE_ORDER = [m for _, m in reversed(TABLE_MODELS)]
IMPORT_ORDER = [m for _, m in TABLE_MODELS]
SEQUENCE_TABLES = [t for t, _ in TABLE_MODELS if t != "settings"]


def _serialize_value(value: Any) -> Any:
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.isoformat()
    if isinstance(value, enum.Enum):
        return value.value
    return value


def _row_to_dict(row: Any) -> dict[str, Any]:
    return {col.name: _serialize_value(getattr(row, col.name)) for col in row.__table__.columns}


def _parse_value(column_name: str, value: Any, enum_map: dict[str, type[enum.Enum]] | None) -> Any:
    if value is None:
        return None
    if enum_map and column_name in enum_map:
        return enum_map[column_name](value)
    if column_name.endswith("_at") or column_name in ("created_at", "last_seen", "updated_at", "sold_at"):
        if isinstance(value, str):
            dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            return dt
    return value


def _dict_to_model(model: type, data: dict[str, Any]) -> Any:
    enum_map = None
    for table_name, fields in ENUM_FIELDS.items():
        if model.__tablename__ == table_name:
            enum_map = fields
            break
    kwargs = {k: _parse_value(k, v, enum_map) for k, v in data.items()}
    return model(**kwargs)


def _collect_group_post_files(campaigns: list[dict[str, Any]]) -> dict[str, str]:
    files: dict[str, str] = {}
    for row in campaigns:
        path = (row.get("image_path") or "").strip()
        if not path or path in files:
            continue
        if not os.path.isfile(path):
            logger.warning("Group post image missing on export: %s", path)
            continue
        with open(path, "rb") as fh:
            files[path] = base64.b64encode(fh.read()).decode("ascii")
    return files


async def export_all_data(session: AsyncSession) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "version": BACKUP_VERSION,
        "exported_at": datetime.now(timezone.utc).isoformat(),
        "tables": {},
        "files": {},
    }
    counts: dict[str, int] = {}

    for table_name, model in TABLE_MODELS:
        result = await session.execute(select(model).order_by(model.id))
        rows = result.scalars().all()
        payload["tables"][table_name] = [_row_to_dict(r) for r in rows]
        counts[table_name] = len(rows)

    payload["files"] = _collect_group_post_files(payload["tables"].get("group_post_campaigns", []))
    payload["meta"] = {"counts": counts, "upload_dir": settings.group_posts_upload_dir}
    return payload


async def _clear_all_tables(session: AsyncSession) -> None:
    for model in DELETE_ORDER:
        await session.execute(delete(model))
    await session.flush()


async def _reset_sequences(session: AsyncSession) -> None:
    for table_name in SEQUENCE_TABLES:
        await session.execute(
            text(
                f"""
                SELECT setval(
                    pg_get_serial_sequence('{table_name}', 'id'),
                    COALESCE((SELECT MAX(id) FROM {table_name}), 1),
                    true
                )
                """
            )
        )


def _restore_group_post_files(files: dict[str, str]) -> int:
    restored = 0
    for path, b64 in files.items():
        if not path or not b64:
            continue
        os.makedirs(os.path.dirname(path) or settings.group_posts_upload_dir, exist_ok=True)
        raw = base64.b64decode(b64)
        with open(path, "wb") as fh:
            fh.write(raw)
        restored += 1
    return restored


def validate_backup_payload(data: dict[str, Any]) -> None:
    if data.get("version") != BACKUP_VERSION:
        raise ValueError(f"Phiên bản backup không hỗ trợ (cần version {BACKUP_VERSION})")
    tables = data.get("tables")
    if not isinstance(tables, dict):
        raise ValueError("File backup không hợp lệ: thiếu 'tables'")
    for table_name, _ in TABLE_MODELS:
        if table_name not in tables:
            raise ValueError(f"File backup thiếu bảng '{table_name}'")
        if not isinstance(tables[table_name], list):
            raise ValueError(f"Dữ liệu bảng '{table_name}' không hợp lệ")


async def import_all_data(session: AsyncSession, data: dict[str, Any]) -> dict[str, Any]:
    validate_backup_payload(data)
    tables: dict[str, list] = data["tables"]

    await _clear_all_tables(session)

    imported: dict[str, int] = {}
    for table_name, model in TABLE_MODELS:
        rows = tables.get(table_name, [])
        for row_data in rows:
            session.add(_dict_to_model(model, row_data))
        imported[table_name] = len(rows)
        await session.flush()

    files = data.get("files") or {}
    restored_files = 0
    if isinstance(files, dict):
        restored_files = _restore_group_post_files(files)

    await _reset_sequences(session)
    await session.commit()
    await invalidate_antiflood_cache()
    await publish_invalidate(
        "orders",
        "stats",
        "products",
        "inventory",
        "customers",
        "sepay",
        "settings",
        "abuse_logs",
        "broadcast",
        "group_posts",
    )

    return {"imported": imported, "restored_files": restored_files}
