from __future__ import annotations

import json
import re
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

VN_TZ = ZoneInfo("Asia/Ho_Chi_Minh")

# 6 lần/ngày: sáng → chiều làm việc, bài cuối 21h (9h tối)
RECOMMENDED_DIGITAL_ACCOUNT_SLOTS = ["09:00", "11:00", "14:00", "17:00", "19:00", "21:00"]

SCHEDULE_PRESETS = [
    {
        "id": "digital_accounts_vn",
        "label_vi": "Giờ làm việc → 9h tối (6 lần/ngày)",
        "description_vi": (
            "9h vào ca · 11h hết token sáng · 14h chiều làm lại · 17h gấp cuối ca · "
            "19h làm thêm/tối · 21h bài cuối — freelancer & làm đồ án tối"
        ),
        "slots": RECOMMENDED_DIGITAL_ACCOUNT_SLOTS,
        "daily_limit": 6,
    },
]


def normalize_slot(value: str) -> str | None:
    raw = (value or "").strip().lower().replace("h", ":").replace(".", ":")
    if not raw:
        return None
    m = re.fullmatch(r"(\d{1,2})(?::(\d{1,2}))?", raw)
    if not m:
        return None
    hour = int(m.group(1))
    minute = int(m.group(2) or 0)
    if hour < 0 or hour > 23 or minute < 0 or minute > 59:
        return None
    return f"{hour:02d}:{minute:02d}"


def parse_schedule_slots(raw: str | list[str] | None) -> list[str]:
    if raw is None:
        return []
    if isinstance(raw, list):
        items = raw
    else:
        text = (raw or "").strip()
        if not text:
            return []
        try:
            parsed = json.loads(text)
            items = parsed if isinstance(parsed, list) else []
        except json.JSONDecodeError:
            items = [part.strip() for part in text.replace(";", ",").split(",")]
    slots: list[str] = []
    seen: set[str] = set()
    for item in items:
        slot = normalize_slot(str(item))
        if slot and slot not in seen:
            seen.add(slot)
            slots.append(slot)
    return sorted(slots)


def serialize_schedule_slots(slots: list[str]) -> str:
    return json.dumps(parse_schedule_slots(slots), ensure_ascii=False)


def slot_vn_datetime(day: date, slot: str) -> datetime:
    hour, minute = map(int, slot.split(":"))
    return datetime(day.year, day.month, day.day, hour, minute, tzinfo=VN_TZ)


def compute_next_post_at(
    *,
    schedule_mode: str,
    schedule_slots: list[str],
    interval_minutes: int,
    from_dt: datetime | None = None,
) -> datetime:
    now = from_dt or datetime.now(timezone.utc)
    if schedule_mode == "slots" and schedule_slots:
        vn_now = now.astimezone(VN_TZ)
        today = vn_now.date()
        for slot in sorted(schedule_slots):
            candidate = slot_vn_datetime(today, slot)
            if candidate > vn_now:
                return candidate.astimezone(timezone.utc)
        first = sorted(schedule_slots)[0]
        tomorrow = today + timedelta(days=1)
        return slot_vn_datetime(tomorrow, first).astimezone(timezone.utc)
    return now + timedelta(minutes=max(1, interval_minutes))


def effective_daily_limit(schedule_mode: str, schedule_slots: list[str], daily_limit: int) -> int:
    if schedule_mode == "slots" and schedule_slots:
        return min(daily_limit, len(schedule_slots)) if daily_limit else len(schedule_slots)
    return daily_limit


def format_slots_vi(slots: list[str]) -> str:
    if not slots:
        return "—"
    return ", ".join(f"{s.replace(':00', 'h').lstrip('0')}" if s.endswith(":00") else s for s in slots)
