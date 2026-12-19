"""The dialogue window stays inside a token budget without losing the new turn."""

from __future__ import annotations

from app.brain import history_budget


def turn(direction: str, text: str) -> dict[str, str]:
    return {"direction": direction, "text": text}


def test_a_short_conversation_is_untouched():
    history = [turn("inbound", "سلام"), turn("outbound", "أهلاً")]
    assert history_budget.trim(history, budget=1000) == history


def test_the_oldest_turns_go_first():
    history = [turn("inbound", "ا" * 100), turn("outbound", "ب" * 100), turn("inbound", "ج" * 10)]
    kept = history_budget.trim(history, budget=60)
    assert kept[-1] == history[-1]
    assert history[0] not in kept


def test_the_newest_turn_survives_even_when_it_alone_is_too_big():
    history = [turn("inbound", "س" * 5000)]
    assert history_budget.trim(history, budget=10) == history


def test_at_least_one_turn_is_kept_when_the_budget_is_tiny():
    history = [turn("inbound", "ا" * 50), turn("outbound", "ب" * 50), turn("inbound", "ج" * 50)]
    kept = history_budget.trim(history, budget=1)
    assert len(kept) >= 1
    assert kept[-1] == history[-1]


def test_order_stays_oldest_first():
    history = [turn("inbound", f"رسالة {index}") for index in range(10)]
    kept = history_budget.trim(history, budget=40)
    assert kept == history[-len(kept):]


def test_an_empty_window_stays_empty():
    assert history_budget.trim([], budget=100) == []
    assert history_budget.trim(None, budget=100) == []


def test_a_bad_budget_falls_back_instead_of_raising():
    history = [turn("inbound", "سلام")]
    assert history_budget.trim(history, budget="not a number") == history
    assert history_budget.trim(history, budget=None) == history


def test_plain_strings_are_accepted_too():
    history = ["ا" * 100, "ب" * 100]
    kept = history_budget.trim(history, budget=50)
    assert kept == history[-1:]


def test_an_empty_turn_still_costs_something():
    assert history_budget.estimate_tokens("") >= 1
    assert history_budget.estimate_tokens(None) >= 1


def test_dropped_counts_the_oldest_turns():
    history = [turn("inbound", "ا" * 100), turn("outbound", "ب" * 100), turn("inbound", "ج")]
    kept = history_budget.trim(history, budget=40)
    assert history_budget.dropped(history, kept) == len(history) - len(kept)
    assert history_budget.dropped(None, None) == 0
