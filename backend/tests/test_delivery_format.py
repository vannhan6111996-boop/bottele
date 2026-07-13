import json
from datetime import datetime, timezone
from unittest.mock import patch

from app.services.delivery_format import (
    build_accounts_bundle_export,
    expand_json_inventory_block,
    format_text_delivery_message,
    format_withdraw_export,
    merge_order_json_file,
    normalize_json_inventory_payload,
    parse_inventory_content,
    parse_inventory_items,
)

SAMPLE_ACCOUNT = {
    "username": "user1",
    "password": "pass1",
    "totpSecret": "SECRET123",
    "connection": {
        "id": "conn-1",
        "email": "user1",
        "name": "user1",
        "accessToken": "token",
        "refreshToken": "refresh",
        "expiresAt": "2026-06-13T01:47:16.728Z",
        "providerSpecificData": {"region": "us-east-1", "authMethod": "idc"},
    },
}

SAMPLE_BUNDLE = {
    "exportedAt": "2026-06-13T02:50:59.422Z",
    "count": 2,
    "accounts": [
        SAMPLE_ACCOUNT,
        {**SAMPLE_ACCOUNT, "username": "user2", "connection": {**SAMPLE_ACCOUNT["connection"], "email": "user2"}},
    ],
}


class _Item:
    def __init__(self, payload: str):
        self.payload = payload


class _Order:
    def __init__(self, code: str, items: list[_Item]):
        self.code = code
        self.inventory_items = items


SAMPLE_CONN = {
    "email": "a@test.com",
    "name": "a@test.com",
    "provider": "codex",
}


def test_expand_accounts_bundle():
    items = expand_json_inventory_block(json.dumps(SAMPLE_BUNDLE))
    assert len(items) == 2
    first = json.loads(items[0])
    assert first["username"] == "user1"


def test_parse_inventory_accounts_bundle():
    items = parse_inventory_content(json.dumps(SAMPLE_BUNDLE), "json_file")
    assert len(items) == 2


def test_parse_inventory_items_accounts_files():
    single = json.dumps(SAMPLE_ACCOUNT)
    items = parse_inventory_items([single, single], "json_file")
    assert len(items) == 2


def test_normalize_single_account():
    raw = normalize_json_inventory_payload(json.dumps(SAMPLE_ACCOUNT))
    data = json.loads(raw)
    assert data["username"] == "user1"
    assert "accounts" not in data


def test_normalize_rejects_multi_account_bundle():
    try:
        normalize_json_inventory_payload(json.dumps(SAMPLE_BUNDLE))
        assert False, "expected ValueError"
    except ValueError as exc:
        assert "1 tài khoản" in str(exc)


@patch("app.services.delivery_format.datetime")
def test_build_accounts_export_filename(mock_dt):
    from app.services import delivery_format

    vn_now = datetime(2026, 6, 13, 9, 50, tzinfo=delivery_format.VN_TZ)
    utc_now = datetime(2026, 6, 13, 2, 50, 59, 422000, tzinfo=timezone.utc)

    def now_side(tz=None):
        if tz is delivery_format.VN_TZ:
            return vn_now
        return utc_now

    mock_dt.now.side_effect = now_side

    content, filename = build_accounts_bundle_export([SAMPLE_ACCOUNT, SAMPLE_ACCOUNT])
    data = json.loads(content)
    assert data["count"] == 2
    assert len(data["accounts"]) == 2
    assert data["exportedAt"].startswith("2026-06-13T02:50:59.")
    assert filename == "2accounts-09-50.json"


def test_merge_order_new_format_export():
    p1 = normalize_json_inventory_payload(json.dumps(SAMPLE_ACCOUNT))
    p2 = normalize_json_inventory_payload(
        json.dumps({**SAMPLE_ACCOUNT, "username": "user2"})
    )
    order = _Order("ORD123", [_Item(p1), _Item(p2)])
    body, name = merge_order_json_file(order)
    data = json.loads(body.decode())
    assert data["count"] == 2
    assert len(data["accounts"]) == 2
    assert re_match_accounts_filename(name, 2)


def test_format_withdraw_new_format():
    p1 = normalize_json_inventory_payload(json.dumps(SAMPLE_ACCOUNT))
    p2 = normalize_json_inventory_payload(
        json.dumps({**SAMPLE_ACCOUNT, "username": "user2"})
    )
    content, filename = format_withdraw_export(
        [p1, p2], delivery_format="json_file", product_name="Kiro"
    )
    data = json.loads(content)
    assert data["count"] == 2
    assert re_match_accounts_filename(filename or "", 2)


def re_match_accounts_filename(name: str, count: int) -> bool:
    import re

    return bool(re.fullmatch(rf"{count}accounts-\d{{2}}-\d{{2}}\.json", name))


def test_legacy_provider_connections_still_work():
    block1 = json.dumps({"providerConnections": [SAMPLE_CONN]})
    block2 = json.dumps({"providerConnections": [{**SAMPLE_CONN, "email": "b@test.com"}]})
    raw = f"{block1}\n---\n{block2}"
    items = parse_inventory_content(raw, "json_file")
    assert len(items) == 2

    p1 = normalize_json_inventory_payload(block1)
    order = _Order("ORD123", [_Item(p1)])
    body, name = merge_order_json_file(order)
    data = json.loads(body.decode())
    assert "providerConnections" in data
    assert name.endswith(".json")


def test_format_withdraw_text_txt_file():
    content, filename = format_withdraw_export(
        ["a:1", "b:2"], delivery_format="text", product_name="Acc VIP"
    )
    assert content == "a:1\nb:2"
    assert filename and filename.endswith(".txt")


def test_format_text_delivery_without_numbers():
    order = _Order("X", [_Item("user:pass1"), _Item("user:pass2")])
    text = format_text_delivery_message(order)
    assert "1." not in text
    assert "2." not in text
    assert "<code>user:pass1</code>" in text
    assert "<code>user:pass2</code>" in text
