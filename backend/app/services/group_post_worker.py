from __future__ import annotations

import asyncio
import logging
import os
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from sqlalchemy import select

from app.core.config import settings
from app.core.db import async_session
from app.models import (
    GroupPostBlock,
    GroupPostCampaign,
    GroupPostCampaignStatus,
    PostedGroupMessage,
    TelegramAccount,
)
from app.services.realtime import publish_invalidate
from app.services.campaign_media import parse_campaign_media_paths
from app.services.group_post_schedule import compute_next_post_at, effective_daily_limit, parse_schedule_slots
from app.services.post_targets import parse_post_targets
from app.services.telethon_account import (
    delete_group_message,
    post_to_group,
)

logger = logging.getLogger(__name__)
VN_TZ = ZoneInfo("Asia/Ho_Chi_Minh")
CAMPAIGN_START_DELAY_SECONDS = 20


def _today_key() -> str:
    return datetime.now(VN_TZ).strftime("%Y-%m-%d")


def _delete_at_from_setting(delete_after_hours: int, now: datetime) -> datetime | None:
    """Giá trị âm = phút (test). Dương = giờ."""
    if delete_after_hours < 0:
        return now + timedelta(minutes=abs(delete_after_hours))
    if delete_after_hours > 0:
        return now + timedelta(hours=delete_after_hours)
    return None


async def mark_campaign_messages_pending_delete(campaign_id: int) -> int:
    async with async_session() as session:
        result = await session.execute(
            select(PostedGroupMessage).where(
                PostedGroupMessage.campaign_id == campaign_id,
                PostedGroupMessage.deleted_at.is_(None),
            )
        )
        rows = list(result.scalars().all())
        for row in rows:
            row.pending_delete = True
        await session.commit()
        return len(rows)


async def _build_account_sessions(session, account_ids: set[int]) -> dict[int, str]:
    sessions: dict[int, str] = {}
    if not account_ids:
        return sessions
    result = await session.execute(select(TelegramAccount).where(TelegramAccount.id.in_(account_ids)))
    for acc in result.scalars().all():
        if (acc.session_string or "").strip():
            sessions[acc.id] = acc.session_string.strip()
    return sessions


async def _first_available_session(session) -> str | None:
    result = await session.execute(select(TelegramAccount).order_by(TelegramAccount.id.asc()))
    for acc in result.scalars().all():
        if (acc.session_string or "").strip():
            return acc.session_string.strip()
    return None


async def _process_deletions() -> None:
    now = datetime.now(timezone.utc)
    async with async_session() as session:
        result = await session.execute(
            select(PostedGroupMessage).where(
                PostedGroupMessage.deleted_at.is_(None),
            )
        )
        due = [
            row
            for row in result.scalars().all()
            if row.pending_delete or (row.delete_at is not None and row.delete_at <= now)
        ]
        if not due:
            return

        account_ids = {row.account_id for row in due if row.account_id is not None}
        sessions = await _build_account_sessions(session, account_ids)
        fallback = None
        if any(row.account_id is None for row in due):
            fallback = await _first_available_session(session)

        changed = False
        for row in due:
            session_string = sessions.get(row.account_id) if row.account_id is not None else fallback
            if not session_string:
                continue
            try:
                await delete_group_message(session_string, row.chat_id, row.message_id)
                row.deleted_at = now
                row.pending_delete = False
                changed = True
            except Exception as exc:
                logger.warning(
                    "Delete failed campaign=%s block=%s chat=%s msg=%s: %s",
                    row.campaign_id,
                    row.block_id,
                    row.chat_id,
                    row.message_id,
                    exc,
                )
        if changed:
            await session.commit()


async def _post_block_round(block_id: int) -> None:
    now = datetime.now(timezone.utc)
    async with async_session() as session:
        block = await session.get(GroupPostBlock, block_id)
        if not block or not block.enabled:
            return
        campaign = await session.get(GroupPostCampaign, block.campaign_id)
        if not campaign or campaign.status != GroupPostCampaignStatus.running.value:
            return
        if not block.account_id:
            return
        account = await session.get(TelegramAccount, block.account_id)
        if not account or not (account.session_string or "").strip():
            return
        session_string = account.session_string.strip()

        today = _today_key()
        if block.posts_today_date != today:
            block.posts_today = 0
            block.posts_today_date = today
        slots = parse_schedule_slots(block.schedule_slots)
        mode = block.schedule_mode or "interval"
        limit = effective_daily_limit(mode, slots, block.daily_limit)
        if block.posts_today >= limit:
            return

        targets = parse_post_targets(block.group_ids)
        delete_at = _delete_at_from_setting(block.delete_after_hours, now)

        for target in targets:
            chat_id = target["chat_id"]
            topic_id = target.get("topic_id")
            try:
                message_ids = await post_to_group(
                    session_string,
                    chat_id,
                    block.message_text,
                    parse_campaign_media_paths(block),
                    topic_id=topic_id,
                )
                for message_id in message_ids:
                    session.add(
                        PostedGroupMessage(
                            campaign_id=campaign.id,
                            block_id=block.id,
                            account_id=account.id,
                            chat_id=chat_id,
                            message_id=message_id,
                            delete_at=delete_at,
                        )
                    )
            except Exception as exc:
                logger.exception(
                    "Post failed campaign=%s block=%s chat=%s: %s", campaign.id, block.id, chat_id, exc
                )

        block.posts_today += 1
        block.posts_today_date = today
        block.last_post_at = now
        block.next_post_at = compute_next_post_at(
            schedule_mode=mode,
            schedule_slots=slots,
            interval_minutes=block.interval_minutes,
            from_dt=now + timedelta(seconds=30),
        )
        await session.commit()
        await publish_invalidate("group_posts")


async def post_test_messages(
    session_string: str,
    targets: list[dict],
    message_text: str,
    media_paths: list[str] | None = None,
    *,
    image_path: str | None = None,
    delete_after_minutes: int = 1,
    account_id: int | None = None,
) -> list[dict[str, int]]:
    now = datetime.now(timezone.utc)
    delete_at = now + timedelta(minutes=max(1, delete_after_minutes))
    posted: list[dict[str, int]] = []
    async with async_session() as session:
        for target in targets:
            chat_id = target["chat_id"]
            topic_id = target.get("topic_id")
            try:
                paths = [p for p in (media_paths or []) if p]
                if not paths and image_path:
                    paths = [image_path]
                message_ids = await post_to_group(
                    session_string,
                    chat_id,
                    message_text,
                    paths,
                    topic_id=topic_id,
                )
                for message_id in message_ids:
                    session.add(
                        PostedGroupMessage(
                            campaign_id=None,
                            account_id=account_id,
                            chat_id=chat_id,
                            message_id=message_id,
                            delete_at=delete_at,
                        )
                    )
                posted.append(
                    {
                        "chat_id": chat_id,
                        "topic_id": topic_id,
                        "message_id": message_ids[0] if message_ids else 0,
                    }
                )
            except Exception as exc:
                logger.exception("Test post failed chat=%s: %s", chat_id, exc)
        await session.commit()
    return posted


async def group_post_worker_tick() -> None:
    await _process_deletions()
    now = datetime.now(timezone.utc)

    async with async_session() as session:
        result = await session.execute(
            select(GroupPostBlock.id)
            .join(GroupPostCampaign, GroupPostBlock.campaign_id == GroupPostCampaign.id)
            .where(
                GroupPostCampaign.status == GroupPostCampaignStatus.running.value,
                GroupPostBlock.enabled.is_(True),
                GroupPostBlock.account_id.is_not(None),
            )
        )
        block_ids = [row[0] for row in result.all()]

    for bid in block_ids:
        async with async_session() as session:
            block = await session.get(GroupPostBlock, bid)
            if not block or not block.enabled or not block.account_id:
                continue
            today = _today_key()
            if block.posts_today_date != today:
                block.posts_today = 0
                block.posts_today_date = today
                await session.commit()
            slots = parse_schedule_slots(block.schedule_slots)
            mode = block.schedule_mode or "interval"
            limit = effective_daily_limit(mode, slots, block.daily_limit)
            if block.posts_today >= limit:
                continue
            if block.next_post_at and block.next_post_at > now:
                continue
        try:
            await _post_block_round(bid)
        except Exception as exc:
            logger.exception("Block tick failed id=%s: %s", bid, exc)


async def group_post_worker_loop() -> None:
    os.makedirs(settings.group_posts_upload_dir, exist_ok=True)
    while True:
        try:
            await group_post_worker_tick()
        except Exception as exc:
            logger.exception("Group post worker error: %s", exc)
        await asyncio.sleep(10)
