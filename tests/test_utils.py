import pytest

from app.utils import clamp, normalize_text


@pytest.mark.parametrize("raw,expected", [
    ("  Hello   World ", "hello world"),
    ("ABC", "abc"),
    ("tab\tand\nnewline", "tab and newline"),
    ("", ""),
])
def test_normalize_text(raw, expected):
    assert normalize_text(raw) == expected


def test_normalize_text_rejects_non_string():
    with pytest.raises(TypeError):
        normalize_text(42)


@pytest.mark.parametrize("value,expected", [(5, 5), (-3, 0), (15, 10), (0, 0), (10, 10)])
def test_clamp(value, expected):
    assert clamp(value, 0, 10) == expected


def test_clamp_rejects_bad_range():
    with pytest.raises(ValueError):
        clamp(1, 10, 0)
