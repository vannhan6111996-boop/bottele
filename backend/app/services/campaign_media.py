from __future__ import annotations

import json
import os
import uuid

from fastapi import HTTPException, UploadFile

from app.core.config import settings
from app.models import GroupPostCampaign

ALLOWED_IMAGE_EXT = {".jpg", ".jpeg", ".png", ".webp", ".gif"}
MAX_IMAGE_BYTES = 10 * 1024 * 1024
MAX_CAMPAIGN_IMAGES = 10


def parse_campaign_media_paths(campaign: GroupPostCampaign) -> list[str]:
    raw = getattr(campaign, "media_paths", None) or "[]"
    paths: list[str] = []
    try:
        if isinstance(raw, str):
            loaded = json.loads(raw) if raw.strip() else []
            if isinstance(loaded, list):
                paths = [p for p in loaded if isinstance(p, str)]
        elif isinstance(raw, list):
            paths = [p for p in raw if isinstance(p, str)]
    except json.JSONDecodeError:
        paths = []
    paths = [p for p in paths if os.path.isfile(p)]
    if paths:
        return paths
    legacy = getattr(campaign, "image_path", None)
    if legacy and os.path.isfile(legacy):
        return [legacy]
    return []


def campaign_has_media(campaign: GroupPostCampaign) -> bool:
    return bool(parse_campaign_media_paths(campaign))


def remove_media_paths(paths: list[str]) -> None:
    for path in paths:
        try:
            if os.path.isfile(path):
                os.remove(path)
        except OSError:
            continue


def clear_campaign_media(campaign: GroupPostCampaign) -> None:
    paths = parse_campaign_media_paths(campaign)
    remove_media_paths(paths)
    campaign.media_paths = "[]"
    campaign.image_path = None


async def save_campaign_images(campaign_id: int, uploads: list[UploadFile]) -> list[str]:
    if not uploads:
        raise HTTPException(status_code=400, detail="Chọn ít nhất một ảnh")
    if len(uploads) > MAX_CAMPAIGN_IMAGES:
        raise HTTPException(status_code=400, detail=f"Tối đa {MAX_CAMPAIGN_IMAGES} ảnh mỗi chiến dịch")

    os.makedirs(settings.group_posts_upload_dir, exist_ok=True)
    saved: list[str] = []
    for upload in uploads:
        ext = os.path.splitext(upload.filename or "")[1].lower()
        if ext not in ALLOWED_IMAGE_EXT:
            raise HTTPException(status_code=400, detail="Chỉ hỗ trợ ảnh jpg/png/webp/gif")
        content = await upload.read()
        if not content:
            continue
        if len(content) > MAX_IMAGE_BYTES:
            raise HTTPException(status_code=400, detail="Mỗi ảnh tối đa 10MB")
        filename = f"{campaign_id}_{uuid.uuid4().hex}{ext}"
        path = os.path.join(settings.group_posts_upload_dir, filename)
        with open(path, "wb") as f:
            f.write(content)
        saved.append(path)
    if not saved:
        raise HTTPException(status_code=400, detail="Không có ảnh hợp lệ")
    return saved


async def replace_campaign_images(campaign: GroupPostCampaign, uploads: list[UploadFile]) -> list[str]:
    old_paths = parse_campaign_media_paths(campaign)
    saved = await save_campaign_images(campaign.id, uploads)
    remove_media_paths(old_paths)
    campaign.media_paths = json.dumps(saved, ensure_ascii=False)
    campaign.image_path = saved[0] if len(saved) == 1 else None
    return saved


async def replace_block_images(block, uploads: list[UploadFile]) -> list[str]:
    old_paths = parse_campaign_media_paths(block)
    saved = await save_campaign_images(block.id, uploads)
    remove_media_paths(old_paths)
    block.media_paths = json.dumps(saved, ensure_ascii=False)
    return saved


def clear_block_media(block) -> None:
    remove_media_paths(parse_campaign_media_paths(block))
    block.media_paths = "[]"
