"""User input validation."""
import re

from app.utils import normalize_text

EMAIL_RE = re.compile(r"^[a-z0-9._%+-]+@[a-z0-9.-]+\.[a-z]{2,}$")


def validate_email(email):
    return bool(EMAIL_RE.match(normalize_text(email)))


def password_problems(password):
    problems = []
    if len(password) < 8:
        problems.append("too short")
    if not re.search(r"[A-Z]", password):
        problems.append("needs an uppercase letter")
    if not re.search(r"[a-z]", password):
        problems.append("needs a lowercase letter")
    if not re.search(r"\d", password):
        problems.append("needs a digit")
    return problems


def is_strong_password(password):
    return not password_problems(password)
