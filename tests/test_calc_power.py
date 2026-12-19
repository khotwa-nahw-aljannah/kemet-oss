"""الأس في الآلة الحاسبة: عيب حقيقي كان بيمنع «2 أس 10» من الشغل."""
import pytest

from app import calc


def test_power_of_integer():
    assert calc.evaluate("2**10") == 1024


def test_square_root_via_fractional_power():
    assert calc.evaluate("144**0.5") == 12


def test_caret_is_still_an_alias_for_power():
    assert calc.evaluate("3^4") == 81


def test_plain_multiplication_is_unchanged():
    assert calc.evaluate("8+3*12") == 44


@pytest.mark.parametrize("expression", ["2**", "**2", "2***3"])
# بند المراجعة px-1-18 — الدليل على إنه مقفول
def test_broken_power_is_refused(expression):
    with pytest.raises(calc.CalcRefused):
        calc.evaluate(expression)
