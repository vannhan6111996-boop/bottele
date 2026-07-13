import re

import pytest

from app.core.i18n import format_price
from app.services.sepay_utils import extract_order_code
from app.services.sepay_webhook import parse_webhook_payload, resolve_order_code
from app.services.welcome import build_welcome_text


def test_format_price_compact_units():
    assert format_price(20_000) == "20k"
    assert format_price(20_500) == "20.5k"
    assert format_price(2_000_000) == "2tr"
    assert format_price(999) == "999đ"


def test_extract_order_code():
    assert extract_order_code("Chuyen tien DH8K2F3A cho shop") == "DH8K2F3A"
    assert extract_order_code("no code here") is None


def test_parse_sepay_webhook_payload():
    data = parse_webhook_payload(
        {"id": 99, "transferAmount": "50000", "content": "DHABC123 nap", "transferType": "in"}
    )
    assert data["transferAmount"] == 50000
    assert resolve_order_code(data) == "DHABC123"


def test_resolve_order_code_from_code_field():
    data = parse_webhook_payload({"id": 1, "transferAmount": 1000, "code": "dhxyz1", "content": ""})
    assert resolve_order_code(data) == "DHXYZ1"


def test_build_welcome_with_extra():
    text = build_welcome_text("vi", "👋 Chào mừng <b>Catt Shop</b>", "Catt Shop")
    assert "Catt Shop" in text
    assert "Hướng dẫn mua hàng" in text
    assert "Giao hàng tự động" in text


def test_build_welcome_without_extra():
    text = build_welcome_text("en", "", "My Shop")
    assert "How to buy" in text
    assert "My Shop" in text
