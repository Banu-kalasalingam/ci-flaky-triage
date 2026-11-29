import pytest

from app.cart import Cart
from app.inventory import Inventory, OutOfStockError


@pytest.fixture
def inventory():
    inv = Inventory()
    inv.add_stock("pen", 100)
    inv.add_stock("book", 5)
    return inv


def test_add_item_reserves_stock(inventory):
    cart = Cart(inventory)
    cart.add_item("book", 250.0, 2)
    assert inventory.available("book") == 3


def test_adding_same_item_twice_merges_lines(inventory):
    cart = Cart(inventory)
    cart.add_item("pen", 10.0, 1)
    cart.add_item("pen", 10.0, 2)
    assert cart.item_count() == 3
    assert len(cart.lines) == 1


def test_cannot_add_more_than_stock(inventory):
    cart = Cart(inventory)
    with pytest.raises(OutOfStockError):
        cart.add_item("book", 250.0, 6)
    assert cart.item_count() == 0


def test_remove_item_releases_stock(inventory):
    cart = Cart(inventory)
    cart.add_item("book", 250.0, 2)
    cart.remove_item("book")
    assert inventory.available("book") == 5
    assert cart.item_count() == 0


def test_remove_missing_item_raises(inventory):
    with pytest.raises(KeyError):
        Cart(inventory).remove_item("ghost")


def test_subtotal_without_bulk_discount(inventory):
    cart = Cart(inventory)
    cart.add_item("pen", 10.0, 3)
    cart.add_item("book", 250.0, 1)
    assert cart.subtotal() == 280.0


def test_subtotal_with_bulk_discount(inventory):
    cart = Cart(inventory)
    cart.add_item("pen", 10.0, 10)
    assert cart.subtotal() == 95.0


def test_total_applies_coupon_then_tax(inventory):
    cart = Cart(inventory)
    cart.add_item("book", 200.0, 1)
    assert cart.total(coupon_percent=10) == 212.4


def test_negative_price_rejected(inventory):
    with pytest.raises(ValueError):
        Cart(inventory).add_item("pen", -1.0)
