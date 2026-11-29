import pytest

from app.pricing import add_tax, apply_discount, bulk_discount_percent


@pytest.mark.parametrize("amount,percent,expected", [
    (100, 10, 90.0),
    (250, 0, 250.0),
    (80, 100, 0.0),
    (99.99, 15, 84.99),
])
def test_apply_discount(amount, percent, expected):
    assert apply_discount(amount, percent) == expected


@pytest.mark.parametrize("percent", [-1, 101])
def test_apply_discount_rejects_bad_percent(percent):
    with pytest.raises(ValueError):
        apply_discount(100, percent)


def test_apply_discount_rejects_negative_amount():
    with pytest.raises(ValueError):
        apply_discount(-5, 10)


def test_add_tax_default_rate():
    assert add_tax(100) == 118.0


def test_add_tax_custom_rate():
    assert add_tax(200, 0.05) == 210.0


def test_add_tax_rejects_negative_rate():
    with pytest.raises(ValueError):
        add_tax(100, -0.1)


@pytest.mark.parametrize("qty,expected", [(1, 0), (9, 0), (10, 5), (49, 5), (50, 15), (120, 15)])
def test_bulk_discount_percent(qty, expected):
    assert bulk_discount_percent(qty) == expected
