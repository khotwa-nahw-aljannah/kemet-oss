"""The calculator: arithmetic only, and a refusal for everything else."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app import calc  # noqa: E402

ELECTROLYSIS = (
    "احسب كتلة النحاس المترسبة عند إمرار تيار 10 أمبير لمدة 965 ثانية "
    "في محلول كبريتات النحاس الثنائي، Cu=63.5."
)
PLAN = """{"steps": [
  {"label": "الشحنة", "expr": "10*965"},
  {"label": "الكتلة المكافئة", "expr": "63.5/2"},
  {"label": "الكتلة", "expr": "@1*@2/96500"}
], "answer_index": 3, "unit": "جرام"}"""


def test_arithmetic_is_worked_out_exactly():
    assert calc.evaluate("(63.5/2)*(10*965)/96500") == pytest.approx(3.175)
    assert calc.evaluate("2+3*4") == pytest.approx(14)
    assert calc.evaluate("(2+3)*4") == pytest.approx(20)
    assert calc.evaluate("-3+1") == pytest.approx(-2)


def test_an_earlier_step_can_be_used_by_number():
    assert calc.evaluate("@1*2", [3.0]) == pytest.approx(6.0)
    with pytest.raises(calc.CalcRefused):
        calc.evaluate("@2*1", [3.0])


@pytest.mark.parametrize(
    "expression",
    [
        '__import__("os")',
        "1;2",
        "open('/etc/passwd')",
        "x+1",
        "1/0",
        "2**9999",
        "",
    ],
)
def test_anything_that_is_not_arithmetic_is_refused(expression):
    with pytest.raises(calc.CalcRefused):
        calc.evaluate(expression)


def test_a_plan_that_is_not_the_shape_asked_for_is_refused():
    with pytest.raises(calc.CalcRefused):
        calc.parse_plan("I cannot help with that")
    with pytest.raises(calc.CalcRefused):
        calc.parse_plan('{"steps": []}')
    with pytest.raises(calc.CalcRefused):
        calc.parse_plan(json.dumps({"steps": [{"label": "x", "expr": "1+1"}] * 9}))


def test_a_plan_inside_a_code_fence_is_still_read():
    plan = calc.parse_plan("```json\n" + PLAN + "\n```")
    assert len(plan["steps"]) == 3
    assert plan["unit"] == "جرام"


def test_the_worked_answer_shows_every_step_and_the_result():
    plan = calc.parse_plan(PLAN)
    steps = calc.run_plan(plan)
    reply = calc.compose(ELECTROLYSIS, plan, steps)
    assert "9650" in reply
    assert "31.75" in reply
    assert "3.175 جرام" in reply
    assert "(محسوبة خطوة بخطوة)" in reply
    # The step reference is shown as the number it stands for, not as «@1».
    assert "@1" not in reply
    assert "9650*31.75/96500" in reply


async def test_a_numeric_question_gets_a_worked_answer():
    async def ask(_prompt):
        return PLAN

    reply = await calc.solve(ELECTROLYSIS, ask)
    assert reply and "3.175 جرام" in reply


async def test_a_plan_with_a_broken_expression_is_refused_not_guessed():
    async def ask(_prompt):
        return '{"steps": [{"label": "x", "expr": "import os"}], "answer_index": 1}'

    assert await calc.solve(ELECTROLYSIS, ask) is None


async def test_a_question_without_numbers_is_not_sent_to_the_calculator():
    async def ask(_prompt):
        raise AssertionError("the calculator must not be asked this")

    assert await calc.solve("إيه حد السرقة؟", ask) is None
    assert calc.looks_numeric("إيه حد السرقة؟") is False
    assert calc.looks_numeric(ELECTROLYSIS) is True
