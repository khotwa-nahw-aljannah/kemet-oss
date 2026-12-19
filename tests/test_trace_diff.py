"""مقارن ترتيب الاستدلال وسجل موضع الخلاف."""
import pytest

from app.brain import trace_diff as diff


def test_the_same_steps_in_the_same_order_are_identical():
    out = diff.compare(["نجمع ٢+٣=٥", "نضرب في ٢=١٠"], ["نجمع 2+3=5", "نضرب في 2=10"])

    assert out["same_conclusion"] is True
    assert out["divergence"]["diverged"] is False


def test_two_different_routes_to_the_same_answer_are_reported_with_the_first_step():
    out = diff.compare(["نجمع ٢+٣=٥", "نضرب في ٢=١٠"], ["نجمع ٢+٣=٥", "نطرح ١=٤", "نضرب ١٠"])

    assert out["same_conclusion"] is True
    assert out["divergence"]["index"] == 1
    assert "الخلاف بدأ من الخطوة 2" in out["text"]


def test_two_different_answers_are_reported_as_such():
    out = diff.compare(["٥+٥=١٠"], ["٥+٥=١١"])

    assert out["same_conclusion"] is False
    assert "نتيجتين مختلفتين" in out["verdict"]


def test_a_longer_trace_is_reported_at_the_extra_step():
    out = diff.first_divergence(["أ", "ب"], ["أ", "ب", "ج"])

    assert out["diverged"] is True and out["index"] == 2
    assert "واحد بس كمل" in out["text"]


def test_the_dispute_log_carries_the_topic_and_the_point_of_difference():
    log = diff.dispute_log(["أ", "ب"], ["أ", "د"], topic="الاستعارة")

    assert log["topic"] == "الاستعارة"
    assert log["index"] == 1 and log["same_before"] == 1
    assert log["left_step"] == "ب" and log["right_step"] == "د"


def test_an_empty_trace_is_refused():
    with pytest.raises(diff.TraceError):
        diff.first_divergence([], ["أ"])


def test_the_comparison_is_reachable_as_a_tool():
    import asyncio

    from app import tool_executor

    out = asyncio.run(tool_executor.execute("logic.compare_traces", {
        "left": ["نجمع ٢+٣=٥", "نضرب في ٢=١٠"],
        "right": ["نجمع ٢+٣=٥", "نطرح ١=٤", "النتيجة ١٠"],
        "topic": "المسألة"}))

    assert out["same_conclusion"] is True
    assert out["index"] == 1
    assert out["dispute"]["topic"] == "المسألة"
