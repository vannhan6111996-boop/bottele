from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_admin, get_db
from app.models import Admin
from app.services.audit import log_admin_action
from app.services.data_backup import BACKUP_CONFIRM, export_all_data, import_all_data

router = APIRouter(prefix="/backup", tags=["backup"])


@router.get("/export")
async def export_backup(
    session: AsyncSession = Depends(get_db),
    admin: Admin = Depends(get_current_admin),
) -> Response:
    payload = await export_all_data(session)
    await log_admin_action(
        session,
        admin.username,
        "backup.export",
        json.dumps(payload.get("meta", {}).get("counts", {}), ensure_ascii=False),
        commit=True,
    )
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    filename = f"bottele-backup-{stamp}.json"
    body = json.dumps(payload, ensure_ascii=False, indent=2).encode("utf-8")
    return Response(
        content=body,
        media_type="application/json",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.post("/import")
async def import_backup(
    body: dict[str, Any],
    session: AsyncSession = Depends(get_db),
    admin: Admin = Depends(get_current_admin),
) -> dict:
    confirm = body.get("confirm")
    if confirm != BACKUP_CONFIRM:
        raise HTTPException(
            status_code=400,
            detail=f'Cần gửi confirm="{BACKUP_CONFIRM}" để ghi đè toàn bộ dữ liệu',
        )
    payload = {k: v for k, v in body.items() if k != "confirm"}
    try:
        result = await import_all_data(session, payload)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        await session.rollback()
        raise HTTPException(status_code=500, detail=f"Import thất bại: {exc}") from exc

    await log_admin_action(
        session,
        admin.username,
        "backup.import",
        json.dumps(result.get("imported", {}), ensure_ascii=False),
        commit=True,
    )
    return {"ok": True, **result}
