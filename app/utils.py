"""Small shared helpers used by several modules."""
import re


def normalize_text(value: str) -> str:
    """Trim, collapse internal whitespace and lowercase a string."""
    if not isinstance(value, str):
        raise TypeError("value must be a string")
    return re.sub(r"\s+", " ", value).strip().lower()


def clamp(value, low, high):
    """Limit value to the range [low, high]."""
    if low > high:
        raise ValueError("low must be <= high")
    return max(low, min(value, high))
