"""A figure he said months ago is not today's figure.

His own words are evidence for what he said, not for what is true now. A
subscription price he mentioned in the spring must not authorise the reply to
state that number as today's price, because prices, rates and fees move. What
does not decay (his name, his school, a preference) is untouched, however old
the memory is.
"""

from datetime import datetime, timedelta, timezone

from app.brain import grounding, memory_rules

NOW = datetime(2026, 12, 9, 12, 0, tzinfo=timezone.utc)
QUESTION = "بكام بقالة أبو حمزة؟"


def _memory(content: str, days_old: int) -> dict:
    return {
        "content": content,
        "created_at": NOW - timedelta(days=days_old),
    }


def test_a_price_he_said_months_ago_cannot_answer_with_that_number():
    old = _memory("بقالة أبو حمزة بـ120 جنيه في الشهر", 120)
    reply = "بقالة أبو حمزة بـ120 جنيه في الشهر."

    sources = memory_rules.current_figure_sources([old], today=NOW) + [QUESTION]
    cleaned, removed = grounding.strip_unsupported(reply, sources)

    assert "120" not in cleaned, (
        "a four-month-old price was allowed to answer as today's price"
    )
    assert removed


def test_a_price_he_said_last_week_still_answers():
    fresh = _memory("بقالة أبو حمزة بـ120 جنيه في الشهر", 6)
    reply = "بقالة أبو حمزة بـ120 جنيه في الشهر."

    sources = memory_rules.current_figure_sources([fresh], today=NOW) + [QUESTION]
    cleaned, _removed = grounding.strip_unsupported(reply, sources)

    assert "120" in cleaned, "a six-day-old price stopped being usable"


def test_what_does_not_decay_is_kept_however_old():
    old = _memory("أحمد في مدرسة الصنايع بدمياط", 900)

    assert memory_rules.current_figure_sources([old], today=NOW) == [
        "أحمد في مدرسة الصنايع بدمياط"
    ]
