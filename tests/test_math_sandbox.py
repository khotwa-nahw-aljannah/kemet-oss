"""sandbox الرياضة: حل رمزي بخطوات، وبلا أي وصول خارجي."""

import pytest

from app.brain import math_sandbox


def test_an_equation_is_solved_not_echoed():
    outcome = math_sandbox.evaluate("x^2 - 4 = 0")
    assert outcome["ok"] is True
    assert outcome["result"] == "[-2, 2]"
    assert outcome["steps"], "لازم خطوات مش نتيجة بس"


def test_a_linear_equation_solves():
    assert math_sandbox.evaluate("2*x + 3 = 11")["result"] == "[4]"


def test_derivative_and_integral_run_inside_the_sandbox():
    assert math_sandbox.evaluate("diff(x**3, x)")["result"] == "3*x**2"
    assert "x**3/3" in math_sandbox.evaluate("integrate(x**2, x)")["result"]


def test_imports_are_refused():
    outcome = math_sandbox.evaluate("__import__('os')")
    assert outcome["ok"] is False
    assert "غير مسموحة" in outcome["error"]


def test_attribute_access_is_refused():
    outcome = math_sandbox.evaluate("x.__class__")
    assert outcome["ok"] is False
    assert "غير مسموح" in outcome["error"]


def test_a_broken_expression_gets_a_plain_message():
    outcome = math_sandbox.evaluate("x**2 +")
    assert outcome["ok"] is False
    assert "Traceback" not in outcome["error"]
    assert "خطأ" not in outcome["error"]


def test_nothing_beyond_sympy_names_is_reachable():
    for attempt in ("open('x')", "os.system('ls')", "eval('1+1')", "exec('x=1')"):
        assert math_sandbox.evaluate(attempt)["ok"] is False, attempt


def test_the_tool_is_registered_and_reachable():
    from app import tool_executor, tool_intent

    assert "math.sandbox" in tool_executor.TOOLS
    assert tool_intent.detect("حل المعادلة x^2 - 4 = 0")[0] == "math.sandbox"
    assert tool_intent.detect("اشتق x^3")[1]["op"] == "diff"


@pytest.mark.asyncio
async def test_the_tool_returns_steps_and_result():
    from app import tool_executor

    result = await tool_executor.TOOLS["math.sandbox"].run(
        {"expression": "x^2 - 4 = 0", "op": "auto"})
    assert "النتيجة" in result["message"]
    assert "[-2, 2]" in result["message"]
