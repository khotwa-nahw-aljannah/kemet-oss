"""الحاسبة: خطوات مفهومة، ومفيش تنفيذ كود."""
from __future__ import annotations

import pytest

from kemet_ext import mathsteps as ms


def test_a_simple_expression_is_solved():
    assert ms.evaluate("2 + 3 * 4") == 14


def test_arabic_multiply_and_divide_symbols_work():
    assert ms.evaluate("6 × 2") == 12
    assert ms.evaluate("8 ÷ 2") == 4


def test_arabic_indic_digits_are_understood():
    assert ms.evaluate("٦ × ٢") == 12
    assert ms.evaluate("١٢ + ٣") == 15


def test_steps_show_each_operation():
    out = ms.steps("2 + 3 * 4")
    assert any("×" in line for line in out)
    assert any("+" in line for line in out)
    assert out[-1].startswith("الناتج النهائي")


def test_solve_returns_value_display_and_steps():
    out = ms.solve("(10 + 5) / 3")
    assert out["value"] == 5
    assert out["display"] == "5"
    assert out["steps"]


def test_a_division_by_zero_is_explained():
    with pytest.raises(ms.MathError):
        ms.evaluate("1 / 0")


def test_a_function_call_outside_the_whitelist_is_refused():
    with pytest.raises(ms.MathError):
        ms.evaluate("__import__('os').system('ls')")


def test_a_name_is_refused():
    with pytest.raises(ms.MathError):
        ms.evaluate("x + 1")


def test_sqrt_is_allowed():
    assert ms.evaluate("sqrt(16)") == 4


def test_a_malformed_expression_is_refused():
    with pytest.raises(ms.MathError):
        ms.evaluate("2 +")


def test_power_is_supported():
    assert ms.evaluate("2 ^ 10") == 1024
