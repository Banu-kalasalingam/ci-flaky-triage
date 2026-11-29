import pytest

from app.inventory import Inventory, OutOfStockError


@pytest.fixture
def inv():
    inventory = Inventory()
    inventory.add_stock("SKU-1", 5)
    return inventory


def test_add_stock_accumulates(inv):
    inv.add_stock("sku-1", 3)
    assert inv.available("SKU-1") == 8


def test_sku_lookup_is_case_and_space_insensitive(inv):
    assert inv.available("  sku-1 ") == 5


def test_reserve_reduces_stock(inv):
    inv.reserve("SKU-1", 2)
    assert inv.available("SKU-1") == 3


def test_reserve_exact_available_quantity(inv):
    inv.reserve("SKU-1", 5)
    assert inv.available("SKU-1") == 0


def test_reserve_too_many_raises(inv):
    with pytest.raises(OutOfStockError):
        inv.reserve("SKU-1", 6)


def test_reserve_unknown_sku_raises(inv):
    with pytest.raises(OutOfStockError):
        inv.reserve("NOPE", 1)


@pytest.mark.parametrize("qty", [0, -3])
def test_add_stock_rejects_non_positive(inv, qty):
    with pytest.raises(ValueError):
        inv.add_stock("SKU-1", qty)


def test_release_returns_stock(inv):
    inv.reserve("SKU-1", 4)
    inv.release("SKU-1", 4)
    assert inv.available("SKU-1") == 5
