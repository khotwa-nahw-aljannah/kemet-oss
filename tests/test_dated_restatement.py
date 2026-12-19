"""A figure he gave months ago is answered with its month, not with silence.

The owner asked for this answer by name: when the only thing that can answer a
figure question is what he told the app months ago, the reply says "you told me
in September it was 120" instead of the honest stall. It never overwrites an
answer that already says something, and it never picks between two memories.
"""

from datetime import datetime, timedelta, timezone

from app.brain import grounding, memory_rules

NOW = datetime(2026, 12, 9, 12, 0, tzinfo=timezone.utc)
QUESTION = "بكام بقالة أبو حمزة؟"


def _memory(content: str, days_old: int) -> dict:
    return {"content": content, "created_at": NOW - timedelta(days=days_old)}


def test_a_figure_he_gave_months_ago_is_restated_with_its_month():
    old = _memory("بقالة أبو حمزة بـ120 جنيه في الشهر", 120)

    reply = memory_rules.dated_fallback(
        grounding.HONEST_UNCERTAIN, QUESTION, [old], today=NOW
    )

    assert reply == "قلتلي في أغسطس إن بقالة أبو حمزة بـ120 جنيه في الشهر"


def test_a_figure_from_last_week_is_left_to_the_normal_answer():
    fresh = _memory("بقالة أبو حمزة بـ120 جنيه في الشهر", 6)

    assert (
        memory_rules.dated_fallback(
            grounding.HONEST_UNCERTAIN, QUESTION, [fresh], today=NOW
        )
        is None
    )


def test_two_aged_figures_are_not_guessed_between():
    first = _memory("بقالة أبو حمزة بـ120 جنيه في الشهر", 120)
    second = _memory("بقالة أبو حمزة بـ90 جنيه في الشهر", 60)

    assert (
        memory_rules.dated_fallback(
            grounding.HONEST_UNCERTAIN, QUESTION, [first, second], today=NOW
        )
        is None
    )


def test_an_aged_figure_about_something_else_is_not_used():
    other = _memory("اشتراك نتفليكس 165 جنيه في الشهر", 120)

    assert (
        memory_rules.dated_fallback(
            grounding.HONEST_UNCERTAIN, QUESTION, [other], today=NOW
        )
        is None
    )


def test_an_answer_that_already_says_something_is_never_overwritten():
    old = _memory("بقالة أبو حمزة بـ120 جنيه في الشهر", 120)

    assert (
        memory_rules.dated_fallback(
            "بقالة أبو حمزة بـ150 جنيه في الشهر", QUESTION, [old], today=NOW
        )
        is None
    )
