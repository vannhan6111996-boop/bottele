import asyncio
import json
import os
import uuid

from aiogram import Bot
from app.bot.defaults import BOT_DEFAULTS
from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, HTTPException, Query, UploadFile
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_admin, get_db
from app.api.schemas import BroadcastOut, PaginatedBroadcasts
from app.core.config import settings
from app.models import Admin, Broadcast, BroadcastStatus
from app.services.broadcast_service import parse_media_paths, send_broadcast
from app.services.realtime import publish_invalidate

router = APIRouter(prefix="/broadcasts", tags=["broadcasts"])

ALLOWED_IMAGE_EXT = {".jpg", ".jpeg", ".png", ".webp", ".gif"}
MAX_IMAGE_BYTES = 10 * 1024 * 1024
MAX_IMAGES = 10


def _broadcast_out(b: Broadcast) -> BroadcastOut:
    return BroadcastOut(
        id=b.id,
        message=b.message,
        target=b.target,
        status=b.status.value,
        sent_count=b.sent_count,
        image_count=len(parse_media_paths(b)),
        created_at=b.created_at,
    )


@router.get("", response_model=PaginatedBroadcasts)
async def list_broadcasts(
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=50, ge=1, le=200),
    session: AsyncSession = Depends(get_db),
    _: Admin = Depends(get_current_admin),
) -> PaginatedBroadcasts:
    total = int((await session.execute(select(func.count()).select_from(Broadcast))).scalar() or 0)
    offset = (page - 1) * limit
    result = await session.execute(
        select(Broadcast).order_by(Broadcast.created_at.desc()).offset(offset).limit(limit)
    )
    items = list(result.scalars().all())
    return PaginatedBroadcasts(
        items=[_broadcast_out(b) for b in items],
        total=total,
        page=page,
        limit=limit,
    )


async def _run_broadcast(broadcast_id: int) -> None:
    from app.core.db import async_session

    bot = Bot(token=settings.bot_token, default=BOT_DEFAULTS)
    async with async_session() as session:
        await send_broadcast(session, bot, broadcast_id)
    await bot.session.close()


async def _save_broadcast_images(broadcast_id: int, images: list[UploadFile]) -> list[str]:
    if not images:
        return []
    if len(images) > MAX_IMAGES:
        raise HTTPException(status_code=400, detail=f"Tối đa {MAX_IMAGES} ảnh mỗi lần gửi")

    os.makedirs(settings.broadcast_upload_dir, exist_ok=True)
    saved: list[str] = []
    for upload in images:
        ext = os.path.splitext(upload.filename or "")[1].lower()
        if ext not in ALLOWED_IMAGE_EXT:
            raise HTTPException(status_code=400, detail="Chỉ hỗ trợ ảnh jpg/png/webp/gif")
        content = await upload.read()
        if not content:
            continue
        if len(content) > MAX_IMAGE_BYTES:
            raise HTTPException(status_code=400, detail="Mỗi ảnh tối đa 10MB")
        filename = f"{broadcast_id}_{uuid.uuid4().hex}{ext}"
        path = os.path.join(settings.broadcast_upload_dir, filename)
        with open(path, "wb") as f:
            f.write(content)
        saved.append(path)
    return saved


@router.post("", response_model=BroadcastOut)
async def create_broadcast(
    background_tasks: BackgroundTasks,
    message: str = Form(""),
    target: str = Form("all"),
    images: list[UploadFile] = File(default=[]),
    session: AsyncSession = Depends(get_db),
    _: Admin = Depends(get_current_admin),
) -> BroadcastOut:
    text = (message or "").strip()
    has_images = bool(images)
    if not text and not has_images:
        raise HTTPException(status_code=400, detail="Nhập nội dung hoặc đính kèm ít nhất một ảnh")

    broadcast = Broadcast(
        message=text,
        target=target,
        status=BroadcastStatus.draft,
        media_paths="[]",
    )
    session.add(broadcast)
    await session.flush()

    paths = await _save_broadcast_images(broadcast.id, images)
    broadcast.media_paths = json.dumps(paths, ensure_ascii=False)

    await session.commit()
    await session.refresh(broadcast)
    await publish_invalidate("broadcast")
    background_tasks.add_task(_run_broadcast, broadcast.id)
    return _broadcast_out(broadcast)


@router.post("/{broadcast_id}/send")
async def trigger_send(
    broadcast_id: int,
    background_tasks: BackgroundTasks,
    session: AsyncSession = Depends(get_db),
    _: Admin = Depends(get_current_admin),
) -> dict:
    result = await session.execute(select(Broadcast).where(Broadcast.id == broadcast_id))
    if not result.scalar_one_or_none():
        raise HTTPException(status_code=404, detail="Broadcast not found")
    background_tasks.add_task(_run_broadcast, broadcast_id)
    return {"ok": True, "message": "Broadcast queued"}
