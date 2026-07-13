from __future__ import annotations

import json
import re
from datetime import datetime, timedelta, timezone
from html import escape

JSON_BLOCK_SEP = re.compile(r"\n---\n")
VN_TZ = timezone(timedelta(hours=7))


def is_json_file_product(product) -> bool:
    return (getattr(product, "delivery_format", None) or "text") == "json_file"


def is_new_account_record(data: dict) -> bool:
    return isinstance(data.get("connection"), dict) and bool(data.get("username"))


def _connection_objects(data: dict) -> list[dict]:
    conns = data.get("providerConnections")
    if not isinstance(conns, list) or not conns:
        raise ValueError("providerConnections phải là mảng không rỗng")
    return [c for c in conns if isinstance(c, dict)]


def is_legacy_provider_connections(data: dict) -> bool:
    return "providerConnections" in data and "accounts" not in data and not is_new_account_record(data)


def extract_accounts(data: object) -> list[dict]:
    if not isinstance(data, dict):
        raise ValueError("JSON phải là object")
    if "accounts" in data:
        accounts = data["accounts"]
        if not isinstance(accounts, list) or not accounts:
            raise ValueError("accounts phải là mảng không rỗng")
        out = [a for a in accounts if isinstance(a, dict)]
        if not out:
            raise ValueError("accounts không có phần tử hợp lệ")
        return out
    if is_new_account_record(data):
        return [data]
    raise ValueError("JSON phải có accounts[] hoặc 1 object tài khoản (username + connection)")


def build_accounts_bundle_export(accounts: list[dict]) -> tuple[str, str]:
    if not accounts:
        raise ValueError("Không có tài khoản để xuất")
    now_vn = datetime.now(VN_TZ)
    now_utc = datetime.now(timezone.utc)
    ms = f"{now_utc.microsecond // 1000:03d}"
    exported_at = now_utc.strftime("%Y-%m-%dT%H:%M:%S.") + f"{ms}Z"
    body = {
        "exportedAt": exported_at,
        "count": len(accounts),
        "accounts": accounts,
    }
    content = json.dumps(body, indent=2, ensure_ascii=False) + "\n"
    filename = f"{len(accounts)}accounts-{now_vn.strftime('%H')}-{now_vn.strftime('%M')}.json"
    return content, filename


def normalize_json_inventory_payload(raw: str) -> str:
    """Mỗi mã kho = 1 tài khoản."""
    data = json.loads(raw.strip())
    if isinstance(data, dict) and is_legacy_provider_connections(data):
        conns = _connection_objects(data)
        if len(conns) != 1:
            raise ValueError("Mỗi mã kho JSON chỉ chứa 1 tài khoản (1 phần tử providerConnections)")
        return json.dumps({"providerConnections": conns}, ensure_ascii=False, separators=(",", ":"))

    accounts = extract_accounts(data)
    if len(accounts) != 1:
        raise ValueError("Mỗi mã kho JSON chỉ chứa 1 tài khoản")
    return json.dumps(accounts[0], ensure_ascii=False, separators=(",", ":"))


def expand_json_inventory_block(raw: str) -> list[str]:
    """Tách 1 block JSON thành nhiều mã kho (mỗi account = 1 acc)."""
    data = json.loads(raw.strip())
    if not isinstance(data, dict):
        raise ValueError("JSON phải là object")

    if is_legacy_provider_connections(data):
        conns = _connection_objects(data)
        return [
            json.dumps({"providerConnections": [conn]}, ensure_ascii=False, separators=(",", ":"))
            for conn in conns
        ]

    accounts = extract_accounts(data)
    return [json.dumps(acc, ensure_ascii=False, separators=(",", ":")) for acc in accounts]


def parse_inventory_items(items: list[str], delivery_format: str) -> list[str]:
    """Mỗi phần tử = 1 file / 1 block độc lập (không cần dòng ---)."""
    payloads: list[str] = []
    for raw in items:
        block = (raw or "").strip()
        if not block:
            continue
        if delivery_format == "json_file":
            payloads.extend(expand_json_inventory_block(block))
        else:
            payloads.extend(line.strip() for line in block.splitlines() if line.strip())
    return payloads


def parse_inventory_content(content: str, delivery_format: str) -> list[str]:
    text = (content or "").strip()
    if not text:
        return []
    if delivery_format == "json_file":
        blocks = JSON_BLOCK_SEP.split(text) if "---" in text else [text]
        items: list[str] = []
        for block in blocks:
            block = block.strip()
            if not block:
                continue
            items.extend(expand_json_inventory_block(block))
        return items
    return [line.strip() for line in text.splitlines() if line.strip()]


def _collect_order_json_payloads(order) -> tuple[list[dict], list[dict]]:
    accounts: list[dict] = []
    legacy_connections: list[dict] = []
    for item in order.inventory_items:
        if not item.payload:
            continue
        data = json.loads(item.payload)
        if not isinstance(data, dict):
            continue
        if is_legacy_provider_connections(data):
            legacy_connections.extend(_connection_objects(data))
        else:
            accounts.extend(extract_accounts(data))
    return accounts, legacy_connections


def merge_order_json_file(order) -> tuple[bytes, str]:
    accounts, legacy_connections = _collect_order_json_payloads(order)
    if accounts:
        content, filename = build_accounts_bundle_export(accounts)
        return content.encode("utf-8"), filename
    if legacy_connections:
        merged = {"providerConnections": legacy_connections}
        body = json.dumps(merged, indent=2, ensure_ascii=False) + "\n"
        filename = f"{order.code}.json"
        first = legacy_connections[0]
        label = first.get("name") or first.get("email")
        if label:
            safe = re.sub(r"[^\w.-]", "_", str(label).split("@")[0])[:48]
            if safe:
                filename = f"{safe}.json" if len(legacy_connections) == 1 else f"{safe}_{order.code}.json"
        return body.encode("utf-8"), filename
    raise ValueError("Đơn không có dữ liệu JSON để giao")


def _safe_slug(label: str, fallback: str = "export") -> str:
    slug = re.sub(r"[^\w.-]", "_", label.split("@")[0])[:48]
    return slug or fallback


def format_withdraw_export(
    payloads: list[str],
    *,
    delivery_format: str,
    product_name: str,
) -> tuple[str, str | None]:
    if not payloads:
        return "", None
    slug = _safe_slug(product_name, "withdraw")

    if delivery_format == "json_file":
        accounts: list[dict] = []
        legacy_connections: list[dict] = []
        for raw in payloads:
            data = json.loads(raw)
            if not isinstance(data, dict):
                continue
            if is_legacy_provider_connections(data):
                legacy_connections.extend(_connection_objects(data))
            else:
                accounts.extend(extract_accounts(data))

        if accounts:
            content, filename = build_accounts_bundle_export(accounts)
            return content, filename

        if legacy_connections:
            content = json.dumps({"providerConnections": legacy_connections}, indent=2, ensure_ascii=False) + "\n"
            if len(legacy_connections) == 1:
                label = legacy_connections[0].get("name") or legacy_connections[0].get("email") or ""
                if label:
                    slug = _safe_slug(str(label), slug)
            filename = f"{slug}.json"
            return content, filename

        return "", None

    content = "\n".join(payloads)
    filename = f"{slug}.txt" if len(payloads) > 1 else None
    return content, filename


def format_text_delivery_message(order) -> str:
    lines: list[str] = []
    for item in order.inventory_items:
        payload = (item.payload or "").strip()
        if payload:
            lines.append(f"<code>{escape(payload)}</code>")
    return "\n".join(lines)
