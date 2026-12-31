
from collector.discovery import _safe_float, _safe_int


def test_safe_float():
    assert _safe_float(1.5) == 1.5
    assert _safe_float("2.5") == 2.5
    assert _safe_float(None) is None
    assert _safe_float("bad") is None


def test_safe_int():
    assert _safe_int(42) == 42
    assert _safe_int("100") == 100
    assert _safe_int(None) is None
    assert _safe_int("bad") is None
