from datetime import datetime, timezone

from app.models import Product
from app.services.flash_sale_notify import (
    FlashSaleSnapshot,
    flash_sale_config_changed,
    has_flash_sale_config,
)


def _product(**kwargs) -> Product:
    defaults = dict(name="Test", description="", price=100_000, is_active=True)
    defaults.update(kwargs)
    return Product(**defaults)


def test_has_flash_sale_config():
    assert has_flash_sale_config(_product(sale_price=80_000)) is True
    assert has_flash_sale_config(_product(sale_price=None)) is False
    assert has_flash_sale_config(_product(sale_price=100_000)) is False


def test_notify_when_flash_sale_newly_set():
    before = FlashSaleSnapshot(None, None, None, None, 100_000)
    after = _product(sale_price=80_000)
    assert flash_sale_config_changed(before, after) is True


def test_no_notify_when_flash_cleared():
    before = FlashSaleSnapshot(80_000, None, None, None, 100_000)
    after = _product(sale_price=None)
    assert flash_sale_config_changed(before, after) is False


def test_notify_when_sale_price_changes():
    before = FlashSaleSnapshot(80_000, None, None, None, 100_000)
    after = _product(sale_price=70_000)
    assert flash_sale_config_changed(before, after) is True


def test_no_notify_when_inactive_product():
    before = FlashSaleSnapshot(None, None, None, None, 100_000)
    after = _product(sale_price=80_000, is_active=False)
    assert flash_sale_config_changed(before, after) is False
