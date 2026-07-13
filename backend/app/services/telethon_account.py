from __future__ import annotations

import json
import logging
import re
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from typing import Any, AsyncIterator

from sqlalchemy import select
from telethon import TelegramClient
from telethon.errors import SessionPasswordNeededError
from telethon.sessions import StringSession

from app.core.config import settings
from app.core.redis_client import get_redis
from app.models import TelegramAccount, TelegramAccountStatus
from app.services.telegram_html import parse_telegram_html, unparse_telegram_html, uses_telegram_html

logger = logging.getLogger(__name__)

PENDING_PREFIX = "telethon:pending:"


def _api_configured() -> bool:
    return bool(settings.telegram_api_id and settings.telegram_api_hash)


def _client(session_string: str = "") -> TelegramClient:
    if not _api_configured():
        raise RuntimeError("Chưa cấu hình TELEGRAM_API_ID và TELEGRAM_API_HASH trong .env")
    return TelegramClient(
        StringSession(session_string),
        settings.telegram_api_id,
        settings.telegram_api_hash,
    )


@asynccontextmanager
async def _connected_client(session_string: str = "", *, require_auth: bool = False) -> AsyncIterator[TelegramClient]:
    """Use connect/disconnect only — never start() (start() reads stdin in Docker)."""
    client = _client(session_string)
    await client.connect()
    try:
        if require_auth and not await client.is_user_authorized():
            raise RuntimeError("Phiên Telegram hết hạn — đăng nhập lại trong Cài đặt")
        yield client
    finally:
        await client.disconnect()


def _account_brief(acc: TelegramAccount) -> dict[str, Any]:
    return {
        "id": acc.id,
        "label": acc.label or "",
        "username": acc.username,
        "first_name": acc.first_name,
        "phone": acc.phone,
        "tg_user_id": acc.tg_user_id,
        "status": acc.status,
        "last_checked_at": acc.last_checked_at.isoformat() if acc.last_checked_at else None,
    }


async def list_accounts(db_session) -> list[TelegramAccount]:
    result = await db_session.execute(select(TelegramAccount).order_by(TelegramAccount.id.asc()))
    return list(result.scalars().all())


async def get_account(db_session, account_id: int) -> TelegramAccount | None:
    return await db_session.get(TelegramAccount, account_id)


async def get_account_session(db_session, account_id: int) -> str:
    acc = await db_session.get(TelegramAccount, account_id)
    if not acc or not (acc.session_string or "").strip():
        raise RuntimeError("Tài khoản Telegram chưa đăng nhập")
    return acc.session_string.strip()


async def resolve_session(db_session, account_id: int | None) -> str:
    """Return session for a given account, or the first connected account when omitted."""
    if account_id is not None:
        return await get_account_session(db_session, account_id)
    accounts = await list_accounts(db_session)
    for acc in accounts:
        if (acc.session_string or "").strip():
            return acc.session_string.strip()
    raise RuntimeError("Chưa đăng nhập tài khoản Telegram nào")


async def accounts_overview(db_session) -> dict[str, Any]:
    configured = _api_configured()
    accounts = await list_accounts(db_session)
    out: list[dict[str, Any]] = []
    changed = False
    for acc in accounts:
        info = _account_brief(acc)
        info["connected"] = False
        info["user"] = None
        if configured and (acc.session_string or "").strip():
            try:
                async with _connected_client(acc.session_string, require_auth=True) as client:
                    me = await client.get_me()
                    acc.tg_user_id = me.id
                    acc.username = me.username
                    acc.first_name = me.first_name
                    acc.phone = me.phone or acc.phone
                    acc.status = TelegramAccountStatus.connected.value
                    info.update(
                        {
                            "connected": True,
                            "status": acc.status,
                            "username": me.username,
                            "first_name": me.first_name,
                            "tg_user_id": me.id,
                            "phone": acc.phone,
                            "user": {
                                "id": me.id,
                                "username": me.username,
                                "first_name": me.first_name,
                                "phone": me.phone,
                            },
                        }
                    )
            except Exception as exc:
                logger.warning("Telethon account %s invalid: %s", acc.id, exc)
                acc.status = TelegramAccountStatus.error.value
                info["status"] = acc.status
                info["error"] = str(exc)
            acc.last_checked_at = datetime.now(timezone.utc)
            info["last_checked_at"] = acc.last_checked_at.isoformat()
            changed = True
        out.append(info)
    if changed:
        await db_session.commit()
    return {"configured": configured, "accounts": out}


async def update_account_label(db_session, account_id: int, label: str) -> dict[str, Any]:
    acc = await db_session.get(TelegramAccount, account_id)
    if not acc:
        raise ValueError("Không tìm thấy tài khoản")
    acc.label = (label or "").strip()
    await db_session.commit()
    await db_session.refresh(acc)
    return _account_brief(acc)


async def delete_account(db_session, account_id: int) -> None:
    acc = await db_session.get(TelegramAccount, account_id)
    if not acc:
        return
    if (acc.session_string or "").strip():
        try:
            async with _connected_client(acc.session_string) as client:
                if await client.is_user_authorized():
                    await client.log_out()
        except Exception as exc:
            logger.warning("Log out account %s failed: %s", account_id, exc)
    await db_session.delete(acc)
    await db_session.commit()


async def _upsert_account_from_client(db_session, client, label: str) -> TelegramAccount:
    me = await client.get_me()
    session_string = client.session.save()
    existing: TelegramAccount | None = None
    if me and me.id:
        res = await db_session.execute(select(TelegramAccount).where(TelegramAccount.tg_user_id == me.id))
        existing = res.scalar_one_or_none()
    if existing:
        acc = existing
        if label:
            acc.label = label
    else:
        acc = TelegramAccount(label=label or (me.first_name or me.username or me.phone or "Tài khoản"))
        db_session.add(acc)
    acc.session_string = session_string
    acc.tg_user_id = me.id
    acc.username = me.username
    acc.first_name = me.first_name
    acc.phone = me.phone
    acc.status = TelegramAccountStatus.connected.value
    acc.last_checked_at = datetime.now(timezone.utc)
    await db_session.commit()
    await db_session.refresh(acc)
    return acc


async def send_login_code(db_session, phone: str, label: str = "") -> dict[str, str]:
    phone = phone.strip().replace(" ", "")
    if not phone.startswith("+"):
        phone = f"+{phone}"
    redis = await get_redis()
    async with _connected_client() as client:
        sent = await client.send_code_request(phone)
        payload = {
            "session": client.session.save(),
            "phone": phone,
            "phone_code_hash": sent.phone_code_hash,
            "label": (label or "").strip(),
        }
        await redis.setex(f"{PENDING_PREFIX}{phone}", 600, json.dumps(payload))
    return {"phone": phone, "message": "Đã gửi mã OTP qua Telegram"}


async def verify_login_code(db_session, phone: str, code: str) -> dict[str, Any]:
    phone = phone.strip().replace(" ", "")
    if not phone.startswith("+"):
        phone = f"+{phone}"
    redis = await get_redis()
    raw = await redis.get(f"{PENDING_PREFIX}{phone}")
    if not raw:
        raise ValueError("Phiên đăng nhập hết hạn, gửi lại mã OTP")
    data = json.loads(raw)
    async with _connected_client(data["session"]) as client:
        try:
            await client.sign_in(phone, code.strip(), phone_code_hash=data["phone_code_hash"])
        except SessionPasswordNeededError:
            await redis.setex(
                f"{PENDING_PREFIX}{phone}:2fa",
                600,
                json.dumps({"session": client.session.save(), "phone": phone, "label": data.get("label", "")}),
            )
            return {"need_password": True, "phone": phone}
        acc = await _upsert_account_from_client(db_session, client, data.get("label", ""))
        await redis.delete(f"{PENDING_PREFIX}{phone}")
        return {"connected": True, "account": _account_brief(acc)}


async def verify_login_password(db_session, phone: str, password: str) -> dict[str, Any]:
    phone = phone.strip().replace(" ", "")
    if not phone.startswith("+"):
        phone = f"+{phone}"
    redis = await get_redis()
    raw = await redis.get(f"{PENDING_PREFIX}{phone}:2fa")
    if not raw:
        raise ValueError("Phiên 2FA hết hạn")
    data = json.loads(raw)
    async with _connected_client(data["session"]) as client:
        await client.sign_in(password=password)
        acc = await _upsert_account_from_client(db_session, client, data.get("label", ""))
        await redis.delete(f"{PENDING_PREFIX}{phone}:2fa")
        return {"connected": True, "account": _account_brief(acc)}


def _chat_public_link(chat_id: int, username: str | None) -> str | None:
    if username:
        return f"https://t.me/{username}"
    raw = str(abs(int(chat_id)))
    if raw.startswith("100") and len(raw) > 3:
        return f"https://t.me/c/{raw[3:]}"
    return None


def _chat_kind(entity: object, is_channel: bool) -> tuple[str, str]:
    from telethon.tl.types import Channel

    if isinstance(entity, Channel):
        if entity.broadcast:
            return "channel", "Kênh"
        if getattr(entity, "megagroup", False):
            return "supergroup", "Siêu nhóm"
    if is_channel:
        return "channel", "Kênh"
    return "group", "Nhóm"


def parse_message_ref(ref: str) -> tuple[str | int, int]:
    raw = (ref or "").strip()
    if not raw:
        raise ValueError("Thiếu link hoặc ID tin nhắn")

    private = re.match(r"(?:https?://)?t\.me/c/(\d+)/(\d+)(?:\?.*)?$", raw, re.I)
    if private:
        return int(f"-100{private.group(1)}"), int(private.group(2))

    public = re.match(r"(?:https?://)?t\.me/([A-Za-z0-9_]+)/(\d+)(?:\?.*)?$", raw, re.I)
    if public:
        slug = public.group(1)
        if slug.lower() not in {"c", "joinchat", "addstickers", "addemoji", "share", "proxy", "socks"}:
            return slug, int(public.group(2))

    if raw.isdigit():
        return "me", int(raw)

    raise ValueError("Link không hợp lệ — dùng t.me/c/.../id, t.me/tenkenh/id hoặc ID tin Saved Messages")


async def list_joined_groups(session_string: str) -> list[dict[str, Any]]:
    from telethon.tl.types import Channel

    stored = (session_string or "").strip()
    if not stored:
        raise RuntimeError("Chưa đăng nhập tài khoản Telegram cá nhân")
    groups: list[dict[str, Any]] = []
    async with _connected_client(stored, require_auth=True) as client:
        async for dialog in client.iter_dialogs():
            if not (dialog.is_group or dialog.is_channel):
                continue
            entity = dialog.entity
            username = getattr(entity, "username", None)
            kind, kind_label = _chat_kind(entity, dialog.is_channel)
            chat_id = dialog.id
            is_forum = isinstance(entity, Channel) and bool(getattr(entity, "forum", False))
            groups.append(
                {
                    "id": chat_id,
                    "title": dialog.title or dialog.name or str(chat_id),
                    "username": username,
                    "is_channel": dialog.is_channel,
                    "is_group": dialog.is_group,
                    "is_forum": is_forum,
                    "kind": kind,
                    "kind_label": kind_label,
                    "link": _chat_public_link(chat_id, username),
                }
            )
    groups.sort(key=lambda g: (g["kind"] != "channel", g["kind"] != "supergroup", (g["title"] or "").lower()))
    return groups


async def list_forum_topics(session_string: str, chat_id: int) -> list[dict[str, Any]]:
    from telethon.tl.functions.channels import GetForumTopicsRequest
    from telethon.tl.types import Channel, ForumTopic

    stored = session_string.strip()
    if not stored:
        raise RuntimeError("Chưa đăng nhập tài khoản Telegram cá nhân")
    async with _connected_client(stored, require_auth=True) as client:
        entity = await client.get_entity(chat_id)
        if not isinstance(entity, Channel) or not getattr(entity, "forum", False):
            return []
        topics: list[dict[str, Any]] = []
        offset_date = 0
        offset_id = 0
        offset_topic = 0
        while True:
            result = await client(
                GetForumTopicsRequest(
                    channel=entity,
                    offset_date=offset_date,
                    offset_id=offset_id,
                    offset_topic=offset_topic,
                    limit=100,
                )
            )
            batch = [t for t in result.topics if isinstance(t, ForumTopic)]
            if not batch:
                break
            for topic in batch:
                topics.append(
                    {
                        "id": int(topic.id),
                        "title": topic.title or f"Chủ đề {topic.id}",
                        "closed": bool(topic.closed),
                    }
                )
            if len(batch) < 100 or len(topics) >= getattr(result, "count", len(topics)):
                break
            last = batch[-1]
            offset_topic = last.id
            offset_id = last.top_message
            offset_date = 0
            for msg in result.messages:
                if msg.id == last.top_message and msg.date:
                    offset_date = int(msg.date.timestamp())
                    break
        return topics


def _format_outgoing_text(text: str) -> tuple[str, list]:
    body = text or ""
    if not uses_telegram_html(body):
        return body, []
    parsed, entities = parse_telegram_html(body)
    return parsed, entities


async def list_saved_messages(session_string: str, limit: int = 30) -> list[dict[str, Any]]:
    from telethon.tl.types import MessageEntityCustomEmoji

    stored = session_string.strip()
    if not stored:
        raise RuntimeError("Chưa đăng nhập tài khoản Telegram cá nhân")
    rows: list[dict[str, Any]] = []
    async with _connected_client(stored, require_auth=True) as client:
        async for msg in client.iter_messages("me", limit=limit):
            if not msg.message:
                continue
            entities = msg.entities or []
            rows.append(
                {
                    "id": msg.id,
                    "date": msg.date.isoformat() if msg.date else None,
                    "preview": (msg.message or "").replace("\n", " ")[:100],
                    "has_custom_emoji": any(isinstance(e, MessageEntityCustomEmoji) for e in entities),
                }
            )
    return rows


def _message_to_html_dict(msg) -> dict[str, str]:
    if not msg or not msg.message:
        raise ValueError("Không tìm thấy tin nhắn hoặc tin không có chữ")
    html_text = unparse_telegram_html(msg.message, msg.entities or [])
    return {"html": html_text, "plain": msg.message}


async def saved_message_to_html(session_string: str, message_id: int) -> dict[str, str]:
    return await import_message_to_html(session_string, str(message_id))


async def import_message_to_html(session_string: str, ref: str) -> dict[str, str]:
    stored = session_string.strip()
    if not stored:
        raise RuntimeError("Chưa đăng nhập tài khoản Telegram cá nhân")
    chat, message_id = parse_message_ref(ref)
    async with _connected_client(stored, require_auth=True) as client:
        msg = await client.get_messages(chat, ids=message_id)
        return _message_to_html_dict(msg)


async def post_to_group(
    session_string: str,
    chat_id: int,
    text: str,
    media_paths: list[str] | None = None,
    *,
    image_path: str | None = None,
    topic_id: int | None = None,
) -> list[int]:
    paths = [p for p in (media_paths or []) if p]
    if not paths and image_path:
        paths = [image_path]
    parsed, entities = _format_outgoing_text(text)
    async with _connected_client(session_string, require_auth=True) as client:
        kwargs: dict[str, Any] = {}
        if entities:
            kwargs["formatting_entities"] = entities
        if topic_id:
            kwargs["reply_to"] = topic_id
        if len(paths) > 1:
            result = await client.send_file(chat_id, paths, caption=parsed or None, **kwargs)
            msgs = result if isinstance(result, list) else [result]
            return [m.id for m in msgs]
        if len(paths) == 1:
            msg = await client.send_file(chat_id, paths[0], caption=parsed or None, **kwargs)
            return [msg.id]
        msg = await client.send_message(chat_id, parsed, **kwargs)
        return [msg.id]


async def delete_group_message(session_string: str, chat_id: int, message_id: int) -> None:
    async with _connected_client(session_string, require_auth=True) as client:
        await client.delete_messages(chat_id, message_id)
