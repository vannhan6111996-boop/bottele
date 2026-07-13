from __future__ import annotations

import json


def parse_post_targets(raw: str) -> list[dict]:
    try:
        data = json.loads(raw or "[]")
    except (TypeError, json.JSONDecodeError):
        return []
    if not data:
        return []
    if isinstance(data[0], int):
        return [{"chat_id": int(x), "topic_id": None, "label": None} for x in data]
    out: list[dict] = []
    for item in data:
        if not isinstance(item, dict) or "chat_id" not in item:
            continue
        out.append(
            {
                "chat_id": int(item["chat_id"]),
                "topic_id": int(item["topic_id"]) if item.get("topic_id") else None,
                "label": item.get("label"),
            }
        )
    return out


def serialize_post_targets(targets: list) -> str:
    rows = []
    for t in targets:
        if hasattr(t, "model_dump"):
            d = t.model_dump()
        elif isinstance(t, dict):
            d = t
        else:
            continue
        rows.append(
            {
                "chat_id": int(d["chat_id"]),
                "topic_id": int(d["topic_id"]) if d.get("topic_id") else None,
                "label": d.get("label"),
            }
        )
    return json.dumps(rows)
