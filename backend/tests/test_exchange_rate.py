from decimal import Decimal

from app.services.exchange_rate import format_usdt_price, vnd_to_usdt_amount


def test_vnd_to_usdt_with_discount():
    usdt = vnd_to_usdt_amount(100_000, 25_000, discount_percent=10)
    assert usdt == Decimal("3.60")


def test_format_usdt_en():
    assert format_usdt_price(Decimal("1.76"), "en") == "$1.76"


def test_format_usdt_vi():
    assert format_usdt_price(Decimal("1.76"), "vi") == "1.76 USDT"
