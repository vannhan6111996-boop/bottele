from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.api.deps import get_current_admin, get_db
from app.api.schemas_group_posts import (
    AccountLabelUpdate,
    AccountsOverviewOut,
    ForumTopicOut,
    GroupPostBlockIn,
    GroupPostBlockOut,
    GroupPostCampaignCreate,
    GroupPostCampaignOut,
    GroupPostCampaignUpdate,
    ImportMessageRequest,
    PaginatedGroupPostCampaigns,
    PostTargetOut,
    SavedMessageHtmlOut,
    SavedMessageOut,
    SchedulePresetOut,
    TelegramGroupOut,
    TelethonSendCodeRequest,
    TelethonVerifyCodeRequest,
    TelethonVerifyPasswordRequest,
)
from app.models import (
    Admin,
    GroupPostBlock,
    GroupPostCampaign,
    GroupPostCampaignStatus,
    PostedGroupMessage,
    TelegramAccount,
)
from app.services.campaign_media import (
    clear_block_media,
    parse_campaign_media_paths,
    remove_media_paths,
    replace_block_images,
    save_campaign_images,
)
from app.services.group_post_schedule import (
    SCHEDULE_PRESETS,
    compute_next_post_at,
    parse_schedule_slots,
    serialize_schedule_slots,
)
from app.services.group_post_worker import (
    CAMPAIGN_START_DELAY_SECONDS,
    mark_campaign_messages_pending_delete,
    post_test_messages,
)
from app.services.post_targets import parse_post_targets, serialize_post_targets
from app.services.realtime import publish_invalidate
from app.services.telethon_account import (
    accounts_overview,
    delete_account,
    import_message_to_html,
    list_forum_topics,
    list_joined_groups,
    list_saved_messages,
    resolve_session,
    saved_message_to_html,
    send_login_code,
    update_account_label,
    verify_login_code,
    verify_login_password,
)

router = APIRouter(prefix="/group-posts", tags=["group-posts"])

DELETE_AFTER_OPTIONS = [
    {"hours": -1, "label_vi": "1 phút (test)"},
    {"hours": -5, "label_vi": "5 phút (test)"},
    {"hours": 24, "label_vi": "1 ngày"},
    {"hours": 48, "label_vi": "2 ngày"},
    {"hours": 72, "label_vi": "3 ngày"},
    {"hours": 168, "label_vi": "7 ngày"},
    {"hours": 0, "label_vi": "Không tự xóa"},
]


def _validate_schedule(mode: str, slots: list[str]) -> None:
    if mode == "slots" and not slots:
        raise HTTPException(status_code=400, detail="Chọn ít nhất một khung giờ đăng")


def _block_out(block: GroupPostBlock, account: TelegramAccount | None, pending: int = 0) -> GroupPostBlockOut:
    targets = [PostTargetOut(**t) for t in parse_post_targets(block.group_ids)]
    media = parse_campaign_media_paths(block)
    return GroupPostBlockOut(
        id=block.id,
        account_id=block.account_id,
        account_label=(account.label if account else None),
        account_username=(account.username if account else None),
        account_connected=(account.status == "connected" if account else False),
        enabled=block.enabled,
        message_text=block.message_text,
        image_count=len(media),
        group_ids=targets,
        interval_minutes=block.interval_minutes,
        schedule_mode=block.schedule_mode or "interval",
        schedule_slots=parse_schedule_slots(block.schedule_slots),
        daily_limit=block.daily_limit,
        delete_after_hours=block.delete_after_hours,
        posts_today=block.posts_today,
        posts_today_date=block.posts_today_date,
        last_post_at=block.last_post_at,
        next_post_at=block.next_post_at,
        pending_messages=pending,
    )


def _campaign_out(campaign: GroupPostCampaign, blocks: list[GroupPostBlockOut]) -> GroupPostCampaignOut:
    return GroupPostCampaignOut(
        id=campaign.id,
        title=campaign.title,
        status=campaign.status,
        created_at=campaign.created_at,
        blocks=blocks,
        total_targets=sum(len(b.group_ids) for b in blocks),
        pending_messages=sum(b.pending_messages for b in blocks),
    )


async def _account_map(session: AsyncSession) -> dict[int, TelegramAccount]:
    result = await session.execute(select(TelegramAccount))
    return {a.id: a for a in result.scalars().all()}


async def _block_pending(session: AsyncSession, block_id: int) -> int:
    return int(
        await session.scalar(
            select(func.count(PostedGroupMessage.id)).where(
                PostedGroupMessage.block_id == block_id,
                PostedGroupMessage.deleted_at.is_(None),
            )
        )
        or 0
    )


async def _load_campaign_out(session: AsyncSession, campaign_id: int) -> GroupPostCampaignOut:
    result = await session.execute(
        select(GroupPostCampaign)
        .options(selectinload(GroupPostCampaign.blocks))
        .where(GroupPostCampaign.id == campaign_id)
    )
    campaign = result.scalar_one_or_none()
    if not campaign:
        raise HTTPException(status_code=404, detail="Campaign not found")
    accounts = await _account_map(session)
    blocks_out: list[GroupPostBlockOut] = []
    for block in sorted(campaign.blocks, key=lambda b: b.id):
        pending = await _block_pending(session, block.id)
        blocks_out.append(_block_out(block, accounts.get(block.account_id), pending))
    return _campaign_out(campaign, blocks_out)


def _apply_block_in(block: GroupPostBlock, payload: GroupPostBlockIn) -> None:
    slots = parse_schedule_slots(payload.schedule_slots)
    _validate_schedule(payload.schedule_mode, slots)
    daily_limit = len(slots) if payload.schedule_mode == "slots" else payload.daily_limit
    block.account_id = payload.account_id
    block.enabled = payload.enabled
    block.message_text = payload.message_text
    block.group_ids = serialize_post_targets(payload.group_ids)
    block.interval_minutes = payload.interval_minutes
    block.schedule_mode = payload.schedule_mode
    block.schedule_slots = serialize_schedule_slots(slots)
    block.daily_limit = daily_limit
    block.delete_after_hours = payload.delete_after_hours


# ---------------------------------------------------------------------------
# Presets / options
# ---------------------------------------------------------------------------


@router.get("/delete-after-options")
async def delete_after_options(_: Admin = Depends(get_current_admin)) -> list[dict]:
    return DELETE_AFTER_OPTIONS


@router.get("/schedule-presets", response_model=list[SchedulePresetOut])
async def schedule_presets(_: Admin = Depends(get_current_admin)) -> list[SchedulePresetOut]:
    return [SchedulePresetOut(**preset) for preset in SCHEDULE_PRESETS]


# ---------------------------------------------------------------------------
# Telegram accounts (multi-account)
# ---------------------------------------------------------------------------


@router.get("/accounts", response_model=AccountsOverviewOut)
async def get_accounts(
    session: AsyncSession = Depends(get_db),
    _: Admin = Depends(get_current_admin),
) -> AccountsOverviewOut:
    return AccountsOverviewOut(**await accounts_overview(session))


@router.post("/accounts/send-code")
async def api_send_code(
    body: TelethonSendCodeRequest,
    session: AsyncSession = Depends(get_db),
    _: Admin = Depends(get_current_admin),
) -> dict:
    try:
        return await send_login_code(session, body.phone, body.label)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/accounts/verify-code")
async def api_verify_code(
    body: TelethonVerifyCodeRequest,
    session: AsyncSession = Depends(get_db),
    _: Admin = Depends(get_current_admin),
) -> dict:
    try:
        return await verify_login_code(session, body.phone, body.code)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/accounts/verify-password")
async def api_verify_password(
    body: TelethonVerifyPasswordRequest,
    session: AsyncSession = Depends(get_db),
    _: Admin = Depends(get_current_admin),
) -> dict:
    try:
        return await verify_login_password(session, body.phone, body.password)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.patch("/accounts/{account_id}")
async def api_update_account(
    account_id: int,
    body: AccountLabelUpdate,
    session: AsyncSession = Depends(get_db),
    _: Admin = Depends(get_current_admin),
) -> dict:
    try:
        return await update_account_label(session, account_id, body.label)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.delete("/accounts/{account_id}")
async def api_delete_account(
    account_id: int,
    session: AsyncSession = Depends(get_db),
    _: Admin = Depends(get_current_admin),
) -> dict:
    await delete_account(session, account_id)
    await publish_invalidate("group_posts")
    return {"ok": True}


# ---------------------------------------------------------------------------
# Telegram data lookups (scoped by account)
# ---------------------------------------------------------------------------


@router.get("/groups", response_model=list[TelegramGroupOut])
async def api_list_groups(
    account_id: int | None = Query(default=None),
    session: AsyncSession = Depends(get_db),
    _: Admin = Depends(get_current_admin),
) -> list[TelegramGroupOut]:
    try:
        stored = await resolve_session(session, account_id)
        groups = await list_joined_groups(stored)
        return [TelegramGroupOut(**g) for g in groups]
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/groups/{chat_id}/topics", response_model=list[ForumTopicOut])
async def api_list_forum_topics(
    chat_id: int,
    account_id: int | None = Query(default=None),
    session: AsyncSession = Depends(get_db),
    _: Admin = Depends(get_current_admin),
) -> list[ForumTopicOut]:
    try:
        stored = await resolve_session(session, account_id)
        topics = await list_forum_topics(stored, chat_id)
        return [ForumTopicOut(**t) for t in topics]
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/saved-messages", response_model=list[SavedMessageOut])
async def api_list_saved_messages(
    account_id: int | None = Query(default=None),
    session: AsyncSession = Depends(get_db),
    _: Admin = Depends(get_current_admin),
) -> list[SavedMessageOut]:
    try:
        stored = await resolve_session(session, account_id)
        rows = await list_saved_messages(stored)
        return [SavedMessageOut(**row) for row in rows]
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/saved-messages/{message_id}/html", response_model=SavedMessageHtmlOut)
async def api_saved_message_html(
    message_id: int,
    account_id: int | None = Query(default=None),
    session: AsyncSession = Depends(get_db),
    _: Admin = Depends(get_current_admin),
) -> SavedMessageHtmlOut:
    try:
        stored = await resolve_session(session, account_id)
        data = await saved_message_to_html(stored, message_id)
        return SavedMessageHtmlOut(**data)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/import-message", response_model=SavedMessageHtmlOut)
async def api_import_message(
    body: ImportMessageRequest,
    session: AsyncSession = Depends(get_db),
    _: Admin = Depends(get_current_admin),
) -> SavedMessageHtmlOut:
    try:
        stored = await resolve_session(session, body.account_id)
        data = await import_message_to_html(stored, body.ref)
        return SavedMessageHtmlOut(**data)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/test-post")
async def api_test_post(
    message_text: str = Form(""),
    group_ids_json: str = Form(...),
    delete_after_minutes: int = Form(1),
    account_id: int | None = Form(default=None),
    block_id: int | None = Form(default=None),
    images: list[UploadFile] = File(default=[]),
    session: AsyncSession = Depends(get_db),
    _: Admin = Depends(get_current_admin),
) -> dict:
    text = (message_text or "").strip()
    if not text and not images:
        raise HTTPException(status_code=400, detail="Cần nội dung hoặc ảnh bài đăng")
    try:
        stored = await resolve_session(session, account_id)
        raw_targets = json.loads(group_ids_json)
        targets = parse_post_targets(serialize_post_targets(raw_targets))
        temp_paths: list[str] = []
        if images:
            temp_paths = await save_campaign_images(0, images)
        try:
            posted = await post_test_messages(
                stored,
                targets,
                text,
                temp_paths,
                delete_after_minutes=delete_after_minutes,
                account_id=account_id,
            )
        finally:
            remove_media_paths(temp_paths)
    except json.JSONDecodeError as exc:
        raise HTTPException(status_code=400, detail="Danh sách nơi đăng không hợp lệ") from exc
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    if not posted:
        raise HTTPException(status_code=400, detail="Không đăng được tin nào — kiểm tra quyền trong nhóm/kênh")
    if block_id:
        block = await session.get(GroupPostBlock, block_id)
        if block:
            block.last_post_at = datetime.now(timezone.utc)
            await session.commit()
            await publish_invalidate("group_posts")
    return {
        "ok": True,
        "posted": posted,
        "delete_after_minutes": delete_after_minutes,
        "message": f"Đã đăng {len(posted)} tin — tự xóa sau {delete_after_minutes} phút",
    }


# ---------------------------------------------------------------------------
# Campaigns (parent) + blocks (per-account)
# ---------------------------------------------------------------------------


@router.get("/campaigns", response_model=PaginatedGroupPostCampaigns)
async def list_campaigns(
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=50, ge=1, le=200),
    session: AsyncSession = Depends(get_db),
    _: Admin = Depends(get_current_admin),
) -> PaginatedGroupPostCampaigns:
    total = int((await session.execute(select(func.count()).select_from(GroupPostCampaign))).scalar() or 0)
    offset = (page - 1) * limit
    result = await session.execute(
        select(GroupPostCampaign)
        .options(selectinload(GroupPostCampaign.blocks))
        .order_by(GroupPostCampaign.id.desc())
        .offset(offset)
        .limit(limit)
    )
    campaigns = list(result.scalars().all())
    accounts = await _account_map(session)
    out: list[GroupPostCampaignOut] = []
    for campaign in campaigns:
        blocks_out: list[GroupPostBlockOut] = []
        for block in sorted(campaign.blocks, key=lambda b: b.id):
            pending = await _block_pending(session, block.id)
            blocks_out.append(_block_out(block, accounts.get(block.account_id), pending))
        out.append(_campaign_out(campaign, blocks_out))
    return PaginatedGroupPostCampaigns(items=out, total=total, page=page, limit=limit)


@router.post("/campaigns", response_model=GroupPostCampaignOut)
async def create_campaign(
    body: GroupPostCampaignCreate,
    session: AsyncSession = Depends(get_db),
    _: Admin = Depends(get_current_admin),
) -> GroupPostCampaignOut:
    campaign = GroupPostCampaign(
        title=body.title,
        status=GroupPostCampaignStatus.draft.value,
    )
    session.add(campaign)
    await session.flush()
    for payload in body.blocks:
        block = GroupPostBlock(campaign_id=campaign.id)
        _apply_block_in(block, payload)
        session.add(block)
    await session.commit()
    await publish_invalidate("group_posts")
    return await _load_campaign_out(session, campaign.id)


@router.put("/campaigns/{campaign_id}", response_model=GroupPostCampaignOut)
async def update_campaign(
    campaign_id: int,
    body: GroupPostCampaignUpdate,
    session: AsyncSession = Depends(get_db),
    _: Admin = Depends(get_current_admin),
) -> GroupPostCampaignOut:
    result = await session.execute(
        select(GroupPostCampaign)
        .options(selectinload(GroupPostCampaign.blocks))
        .where(GroupPostCampaign.id == campaign_id)
    )
    campaign = result.scalar_one_or_none()
    if not campaign:
        raise HTTPException(status_code=404, detail="Campaign not found")
    if campaign.status == GroupPostCampaignStatus.running.value:
        raise HTTPException(status_code=400, detail="Dừng chiến dịch trước khi sửa")

    if body.title is not None:
        campaign.title = body.title

    if body.blocks is not None:
        existing = {block.id: block for block in campaign.blocks}
        seen: set[int] = set()
        for payload in body.blocks:
            if payload.id and payload.id in existing:
                block = existing[payload.id]
                _apply_block_in(block, payload)
                seen.add(payload.id)
            else:
                block = GroupPostBlock(campaign_id=campaign.id)
                _apply_block_in(block, payload)
                session.add(block)
        for block_id, block in existing.items():
            if block_id not in seen:
                clear_block_media(block)
                await session.delete(block)

    await session.commit()
    await publish_invalidate("group_posts")
    return await _load_campaign_out(session, campaign_id)


@router.post("/blocks/{block_id}/image", response_model=GroupPostCampaignOut)
async def upload_block_image(
    block_id: int,
    images: list[UploadFile] = File(default=[]),
    session: AsyncSession = Depends(get_db),
    _: Admin = Depends(get_current_admin),
) -> GroupPostCampaignOut:
    block = await session.get(GroupPostBlock, block_id)
    if not block:
        raise HTTPException(status_code=404, detail="Không tìm thấy khối")
    campaign = await session.get(GroupPostCampaign, block.campaign_id)
    if campaign and campaign.status == GroupPostCampaignStatus.running.value:
        raise HTTPException(status_code=400, detail="Dừng chiến dịch trước khi đổi ảnh")
    await replace_block_images(block, images)
    await session.commit()
    await publish_invalidate("group_posts")
    return await _load_campaign_out(session, block.campaign_id)


@router.delete("/blocks/{block_id}/image", response_model=GroupPostCampaignOut)
async def remove_block_image(
    block_id: int,
    session: AsyncSession = Depends(get_db),
    _: Admin = Depends(get_current_admin),
) -> GroupPostCampaignOut:
    block = await session.get(GroupPostBlock, block_id)
    if not block:
        raise HTTPException(status_code=404, detail="Không tìm thấy khối")
    clear_block_media(block)
    await session.commit()
    await publish_invalidate("group_posts")
    return await _load_campaign_out(session, block.campaign_id)


async def _enabled_blocks(session: AsyncSession, campaign_id: int) -> list[GroupPostBlock]:
    result = await session.execute(
        select(GroupPostBlock).where(
            GroupPostBlock.campaign_id == campaign_id,
            GroupPostBlock.enabled.is_(True),
        )
    )
    return list(result.scalars().all())


def _block_ready(block: GroupPostBlock) -> None:
    if not block.account_id:
        raise HTTPException(status_code=400, detail="Mỗi khối phải chọn một tài khoản Telegram")
    if not parse_post_targets(block.group_ids):
        raise HTTPException(status_code=400, detail="Mỗi khối cần chọn ít nhất một nhóm hoặc chủ đề")
    if not (block.message_text or "").strip() and not parse_campaign_media_paths(block):
        raise HTTPException(status_code=400, detail="Mỗi khối cần nội dung hoặc ảnh")


@router.post("/campaigns/{campaign_id}/start", response_model=GroupPostCampaignOut)
async def start_campaign(
    campaign_id: int,
    session: AsyncSession = Depends(get_db),
    _: Admin = Depends(get_current_admin),
) -> GroupPostCampaignOut:
    campaign = await session.get(GroupPostCampaign, campaign_id)
    if not campaign:
        raise HTTPException(status_code=404, detail="Campaign not found")

    blocks = await _enabled_blocks(session, campaign_id)
    if not blocks:
        raise HTTPException(status_code=400, detail="Bật ít nhất một khối để chạy chiến dịch")

    overview = await accounts_overview(session)
    connected_ids = {a["id"] for a in overview["accounts"] if a.get("connected")}
    now = datetime.now(timezone.utc)
    for block in blocks:
        _block_ready(block)
        if block.account_id not in connected_ids:
            raise HTTPException(
                status_code=400,
                detail="Một tài khoản trong chiến dịch chưa đăng nhập — kiểm tra tại Cài đặt",
            )
        slots = parse_schedule_slots(block.schedule_slots)
        mode = block.schedule_mode or "interval"
        _validate_schedule(mode, slots)
        if block.last_post_at:
            block.next_post_at = compute_next_post_at(
                schedule_mode=mode,
                schedule_slots=slots,
                interval_minutes=block.interval_minutes,
                from_dt=block.last_post_at,
            )
        else:
            block.next_post_at = now + timedelta(seconds=CAMPAIGN_START_DELAY_SECONDS)
        block.last_post_at = None

    campaign.status = GroupPostCampaignStatus.running.value
    await session.commit()
    await publish_invalidate("group_posts")
    return await _load_campaign_out(session, campaign_id)


@router.post("/campaigns/{campaign_id}/pause", response_model=GroupPostCampaignOut)
async def pause_campaign(
    campaign_id: int,
    session: AsyncSession = Depends(get_db),
    _: Admin = Depends(get_current_admin),
) -> GroupPostCampaignOut:
    campaign = await session.get(GroupPostCampaign, campaign_id)
    if not campaign:
        raise HTTPException(status_code=404, detail="Campaign not found")
    if campaign.status != GroupPostCampaignStatus.running.value:
        raise HTTPException(status_code=400, detail="Chỉ tạm dừng chiến dịch đang chạy")
    campaign.status = GroupPostCampaignStatus.paused.value
    await session.commit()
    await publish_invalidate("group_posts")
    return await _load_campaign_out(session, campaign_id)


@router.post("/campaigns/{campaign_id}/resume", response_model=GroupPostCampaignOut)
async def resume_campaign(
    campaign_id: int,
    session: AsyncSession = Depends(get_db),
    _: Admin = Depends(get_current_admin),
) -> GroupPostCampaignOut:
    campaign = await session.get(GroupPostCampaign, campaign_id)
    if not campaign:
        raise HTTPException(status_code=404, detail="Campaign not found")
    if campaign.status != GroupPostCampaignStatus.paused.value:
        raise HTTPException(status_code=400, detail="Chỉ tiếp tục chiến dịch đang tạm dừng")

    blocks = await _enabled_blocks(session, campaign_id)
    if not blocks:
        raise HTTPException(status_code=400, detail="Bật ít nhất một khối để chạy chiến dịch")
    overview = await accounts_overview(session)
    connected_ids = {a["id"] for a in overview["accounts"] if a.get("connected")}
    now = datetime.now(timezone.utc)
    for block in blocks:
        if block.account_id not in connected_ids:
            raise HTTPException(
                status_code=400,
                detail="Một tài khoản trong chiến dịch chưa đăng nhập — kiểm tra tại Cài đặt",
            )
        slots = parse_schedule_slots(block.schedule_slots)
        mode = block.schedule_mode or "interval"
        if not block.next_post_at or block.next_post_at <= now:
            block.next_post_at = compute_next_post_at(
                schedule_mode=mode,
                schedule_slots=slots,
                interval_minutes=block.interval_minutes,
                from_dt=now,
            )

    campaign.status = GroupPostCampaignStatus.running.value
    await session.commit()
    await publish_invalidate("group_posts")
    return await _load_campaign_out(session, campaign_id)


@router.post("/campaigns/{campaign_id}/delete-messages")
async def delete_campaign_messages(
    campaign_id: int,
    session: AsyncSession = Depends(get_db),
    _: Admin = Depends(get_current_admin),
) -> dict:
    campaign = await session.get(GroupPostCampaign, campaign_id)
    if not campaign:
        raise HTTPException(status_code=404, detail="Campaign not found")
    queued = await mark_campaign_messages_pending_delete(campaign_id)
    if queued == 0:
        raise HTTPException(status_code=400, detail="Không có tin nào để xóa trong chiến dịch này")
    await publish_invalidate("group_posts")
    return {
        "ok": True,
        "queued": queued,
        "message": f"Đã xếp hàng xóa {queued} tin — worker sẽ xóa dần trên Telegram",
    }


@router.post("/campaigns/{campaign_id}/stop", response_model=GroupPostCampaignOut)
async def stop_campaign(
    campaign_id: int,
    session: AsyncSession = Depends(get_db),
    _: Admin = Depends(get_current_admin),
) -> GroupPostCampaignOut:
    campaign = await session.get(GroupPostCampaign, campaign_id)
    if not campaign:
        raise HTTPException(status_code=404, detail="Campaign not found")
    campaign.status = GroupPostCampaignStatus.stopped.value
    result = await session.execute(
        select(GroupPostBlock).where(GroupPostBlock.campaign_id == campaign_id)
    )
    for block in result.scalars().all():
        block.next_post_at = None
    await session.commit()
    await publish_invalidate("group_posts")
    await mark_campaign_messages_pending_delete(campaign_id)
    return await _load_campaign_out(session, campaign_id)


@router.delete("/campaigns/{campaign_id}")
async def delete_campaign(
    campaign_id: int,
    session: AsyncSession = Depends(get_db),
    _: Admin = Depends(get_current_admin),
) -> dict:
    result = await session.execute(
        select(GroupPostCampaign)
        .options(selectinload(GroupPostCampaign.blocks))
        .where(GroupPostCampaign.id == campaign_id)
    )
    campaign = result.scalar_one_or_none()
    if not campaign:
        raise HTTPException(status_code=404, detail="Campaign not found")
    if campaign.status in {
        GroupPostCampaignStatus.running.value,
        GroupPostCampaignStatus.paused.value,
    }:
        raise HTTPException(status_code=400, detail="Dừng chiến dịch trước khi xóa")
    for block in campaign.blocks:
        clear_block_media(block)
    await session.delete(campaign)
    await session.commit()
    await publish_invalidate("group_posts")
    return {"ok": True}
