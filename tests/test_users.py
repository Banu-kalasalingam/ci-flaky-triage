import pytest

from app.users import is_strong_password, password_problems, validate_email


@pytest.mark.parametrize("email", [
    "student@kalasalingam.ac.in",
    "  User.Name@Example.COM ",
    "a+tag@mail.org",
])
def test_valid_emails(email):
    assert validate_email(email)


@pytest.mark.parametrize("email", ["no-at-sign.com", "a@b", "@example.com", "two@@example.com", ""])
def test_invalid_emails(email):
    assert not validate_email(email)


def test_strong_password_accepted():
    assert is_strong_password("Secure123")


@pytest.mark.parametrize("password,problem", [
    ("Abc1234", "too short"),
    ("secure123", "needs an uppercase letter"),
    ("SECURE123", "needs a lowercase letter"),
    ("SecurePass", "needs a digit"),
])
def test_password_problems_reported(password, problem):
    assert problem in password_problems(password)
    assert not is_strong_password(password)
