import pytest

from app.services.pricing import calculate_discount, calculate_order_amounts


def test_percent_discount():
    from app.models import Coupon

    coupon = Coupon(code="SALE10", discount_type="percent", discount_value=10)
    assert calculate_discount(100_000, coupon) == 10_000
    sub, disc, total = calculate_order_amounts(100_000, coupon)
    assert sub == 100_000
    assert disc == 10_000
    assert total == 90_000


def test_percent_discount_with_cap():
    from app.models import Coupon

    coupon = Coupon(code="SALE50", discount_type="percent", discount_value=50, max_discount=20_000)
    assert calculate_discount(100_000, coupon) == 20_000


def test_fixed_discount():
    from app.models import Coupon

    coupon = Coupon(code="OFF5K", discount_type="fixed", discount_value=5_000)
    sub, disc, total = calculate_order_amounts(33_000, coupon)
    assert disc == 5_000
    assert total == 28_000


def test_fixed_discount_not_exceed_subtotal():
    from app.models import Coupon

    coupon = Coupon(code="BIG", discount_type="fixed", discount_value=50_000)
    assert calculate_discount(10_000, coupon) == 10_000
