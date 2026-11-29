# Pricing rules used by the cart: discounts, bulk discounts and tax.
"""Price calculations: discounts, bulk discounts and tax."""

TAX_RATE = 0.18  # 18% GST


def apply_discount(amount, percent):
    """Return amount after a percentage discount, rounded to 2 decimals."""
    if amount < 0:
        raise ValueError("amount must be non-negative")
    if not 0 <= percent <= 100:
        raise ValueError("percent must be between 0 and 100")
    return round(amount * (100 - percent) / 100, 2)


def add_tax(amount, rate=TAX_RATE):
    """Return amount including tax."""
    if rate < 0:
        raise ValueError("rate must be non-negative")
    return round(amount * (1 + rate), 2)


def bulk_discount_percent(quantity):
    """Discount percentage for buying many units of the same item."""
    if quantity >= 50:
        return 15
    if quantity >= 10:
        return 5
    return 0
