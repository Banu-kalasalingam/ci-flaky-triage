"""Shopping cart that reserves stock and computes totals."""
from app.inventory import Inventory
from app.pricing import add_tax, apply_discount, bulk_discount_percent


class Cart:
    def __init__(self, inventory: Inventory):
        self.inventory = inventory
        self.lines = {}  # sku -> [unit_price, quantity]

    def add_item(self, sku, unit_price, qty=1):
        if unit_price < 0:
            raise ValueError("price must be non-negative")
        self.inventory.reserve(sku, qty)
        line = self.lines.setdefault(sku, [unit_price, 0])
        line[1] += qty

    def remove_item(self, sku):
        if sku not in self.lines:
            raise KeyError(sku)
        _price, qty = self.lines.pop(sku)
        self.inventory.release(sku, qty)

    def item_count(self):
        return sum(qty for _price, qty in self.lines.values())

    def subtotal(self):
        total = 0.0
        for price, qty in self.lines.values():
            total += apply_discount(price * qty, bulk_discount_percent(qty))
        return round(total, 2)

    def total(self, coupon_percent=0):
        return add_tax(apply_discount(self.subtotal(), coupon_percent))
