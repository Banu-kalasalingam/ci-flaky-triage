"""In-memory stock management."""
from app.utils import normalize_text


class OutOfStockError(Exception):
    """Raised when more units are requested than are available."""


class Inventory:
    def __init__(self):
        self._stock = {}

    def add_stock(self, sku, qty):
        if qty <= 0:
            raise ValueError("quantity must be positive")
        key = normalize_text(sku)
        self._stock[key] = self._stock.get(key, 0) + qty

    def available(self, sku):
        return self._stock.get(normalize_text(sku), 0)

    def reserve(self, sku, qty):
        if qty <= 0:
            raise ValueError("quantity must be positive")
        key = normalize_text(sku)
        if self._stock.get(key, 0) < qty:
            raise OutOfStockError(f"not enough stock for {key}")
        self._stock[key] -= qty

    def release(self, sku, qty):
        self.add_stock(sku, qty)
