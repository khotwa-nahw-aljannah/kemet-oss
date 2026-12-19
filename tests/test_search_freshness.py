"""كشف قدم المعلومات: النتيجة المحفوظة بتقول عمرها، ما تتقالش كأنها لسه جاية."""

import time

from app import tool_executor


def _result(text="لقيت نتيجة"):
    return {"query": "سعر", "engine": "test", "results": [], "text": text}


def test_a_cached_result_carries_its_age():
    aged = tool_executor._with_age(_result(), time.time() - 12 * 60)

    assert aged["cached"] is True
    assert aged["age_minutes"] == 12
    assert "نتايج محفوظة من 12 دقيقة" in aged["text"]


def test_an_hour_old_result_says_hours():
    aged = tool_executor._with_age(_result(), time.time() - 3 * 3600)

    assert "من 3 ساعة" in aged["text"]


def test_the_age_is_not_added_twice():
    once = tool_executor._with_age(_result(), time.time() - 600)

    twice = tool_executor._with_age(once, time.time() - 600)

    assert twice["text"].count("نتايج محفوظة") == 1


def test_a_fresh_result_keeps_its_text():
    aged = tool_executor._with_age(_result(), time.time())

    assert "أقل من دقيقة" in aged["text"]
