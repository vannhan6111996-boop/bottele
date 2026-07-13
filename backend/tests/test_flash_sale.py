from datetime import datetime, timedelta, timezone

from app.models import Coupon, Product
from app.services.flash_sale import (
    allocate_flash_units,
    flash_slots_remaining,
    get_effective_unit_price,
    is_flash_sale_active,
)
from app.services.pricing import calculate_full_order


def _product(**kwargs) -> Product:
    defaults = dict(
        name="Test",
        description="",
        price=100_000,
        warranty_type="1d",
    )
    defaults.update(kwargs)
    return Product(**defaults)


def test_flash_sale_active_when_in_window():
    now = datetime(2026, 6, 4, 12, 0, tzinfo=timezone.utc)
    p = _product(
        sale_price=80_000,
        sale_starts_at=now - timedelta(hours=1),
        sale_ends_at=now + timedelta(hours=1),
    )
    assert is_flash_sale_active(p, now) is True
    assert get_effective_unit_price(p, now) == 80_000


def test_flash_sale_inactive_before_start():
    now = datetime(2026, 6, 4, 12, 0, tzinfo=timezone.utc)
    p = _product(
        sale_price=80_000,
        sale_starts_at=now + timedelta(hours=1),
        sale_ends_at=now + timedelta(hours=2),
    )
    assert is_flash_sale_active(p, now) is False
    assert get_effective_unit_price(p, now) == 100_000


def test_flash_sale_inactive_when_sale_price_not_lower():
    p = _product(sale_price=100_000)
    assert is_flash_sale_active(p) is False


def test_flash_sale_inactive_when_slots_exhausted():
    p = _product(sale_price=80_000, sale_quantity_limit=5, sale_quantity_sold=5)
    assert is_flash_sale_active(p) is False
    assert get_effective_unit_price(p) == 100_000


def test_allocate_partial_flash_units():
    p = _product(sale_price=80_000, sale_quantity_limit=5, sale_quantity_sold=4)
    assert flash_slots_remaining(p) == 1
    assert allocate_flash_units(p, 2) == (1, 1)


def test_full_order_flash_plus_coupon():
    coupon = Coupon(code="OFF10", discount_type="percent", discount_value=10)
    subtotal, flash, coupon_disc, total, applied, flash_units, regular_units = calculate_full_order(
        100_000,
        2,
        sale_unit_price=80_000,
        coupon=coupon,
    )
    assert subtotal == 200_000
    assert flash == 40_000
    assert coupon_disc == 16_000
    assert total == 144_000
    assert applied is True
    assert flash_units == 2
    assert regular_units == 0


def test_full_order_partial_flash():
    subtotal, flash, coupon_disc, total, applied, flash_units, regular_units = calculate_full_order(
        100_000,
        2,
        sale_unit_price=80_000,
        flash_qty=1,
    )
    assert subtotal == 200_000
    assert flash == 20_000
    assert total == 180_000
    assert applied is True
    assert flash_units == 1
    assert regular_units == 1
    assert coupon_disc == 0
