"""مراجع الرسم الحيوي: محاور ونقاط حقيقية، والادعاء بيتحاكم بالأرقام."""
import pytest

from app.brain import graph_read as graph

AXES = {
    "x_label": "الزمن", "x_unit": "ثانية", "y_label": "المسافة", "y_unit": "متر",
    "x_min": 0, "x_max": 10, "y_min": 0, "y_max": 50,
    "points": [[0, 0], [2, 10], [4, 20], [6, 30]],
}


def test_the_axes_are_described_from_real_values():
    axes = graph.build(AXES)

    text = graph.describe(axes)
    assert "الزمن (ثانية)" in text and "المسافة (متر)" in text
    assert "4 نقطة" in text


def test_a_value_claim_is_checked_by_interpolation():
    axes = graph.build(AXES)

    right = graph.check(axes, {"type": "value", "x": 3, "y": 15})
    wrong = graph.check(axes, {"type": "value", "x": 3, "y": 40})

    assert right["ok"] is True and right["actual"] == 15
    assert wrong["ok"] is False and "مش مطابق" in wrong["text"]


def test_a_value_outside_the_axis_range_is_refused():
    axes = graph.build(AXES)

    with pytest.raises(graph.GraphError):
        graph.check(axes, {"type": "value", "x": 12, "y": 60})


def test_a_wrong_unit_is_refused_before_any_arithmetic():
    axes = graph.build(AXES)

    out = graph.check(axes, {"type": "value", "x": 3, "y": 15, "unit": "كيلومتر"})

    assert out["ok"] is False and "كيلومتر" in out["text"]


def test_a_trend_claim_that_contradicts_the_points_is_refused():
    axes = graph.build(AXES)

    right = graph.check(axes, {"type": "trend", "direction": "طردي"})
    wrong = graph.check(axes, {"type": "trend", "direction": "عكسي"})

    assert right["ok"] is True and right["actual"] == "طردي"
    assert wrong["ok"] is False and "عكسي" in wrong["text"]


def test_swapping_the_two_axes_is_caught():
    axes = graph.build(AXES)

    out = graph.check(axes, {"type": "axes", "x_label": "المسافة", "y_label": "الزمن"})

    assert out["ok"] is False
    assert "المحور الأفقي اسمه «الزمن»" in out["text"]


def test_incomplete_axes_are_refused_instead_of_guessed():
    with pytest.raises(graph.GraphError):
        graph.build({"x_label": "الزمن", "y_label": "المسافة"})
    with pytest.raises(graph.GraphError):
        graph.build({**AXES, "x_label": ""})


def test_the_reviewer_is_reachable_as_a_tool():
    import asyncio

    from app import tool_executor

    out = asyncio.run(tool_executor.execute(
        "graph.check_reading", {"axes": AXES, "claim": {"type": "trend", "direction": "طردي"}}))
    bad = asyncio.run(tool_executor.execute(
        "graph.check_reading", {"axes": AXES, "claim": {"type": "trend", "direction": "ثابت"}}))

    assert out["ok"] is True
    assert bad["ok"] is False and "ثابت" in bad["text"]
