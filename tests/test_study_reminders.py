"""تذكيرات الدراسة."""
from __future__ import annotations

from app.brain import study_reminders as sr


def test_days_to_exam_is_computed_not_recalled():
    result = sr.days_to_exam("2026-12-20", today="2026-12-16")
    assert result["days"] == 4
    assert "4" in result["line"]


def test_exam_today_and_past_dates_are_handled():
    assert sr.days_to_exam("2026-12-16", today="2026-12-16")["days"] == 0
    assert sr.days_to_exam("2026-12-10", today="2026-12-16")["days"] < 0


def test_a_bad_date_asks_for_a_clear_one():
    assert sr.days_to_exam("مش تاريخ")["days"] is None


def test_the_streak_counts_consecutive_days_only():
    assert sr.streak(["2026-12-14", "2026-12-15", "2026-12-16"])["streak"] == 3
    assert sr.streak(["2026-12-10", "2026-12-15", "2026-12-16"])["streak"] == 2


def test_no_days_means_no_line():
    assert sr.streak([])["line"] == ""


def test_overlapping_slots_conflict_and_adjacent_ones_do_not():
    assert sr.conflict("16:00", "17:00", "16:30", "18:00") is True
    assert sr.conflict("16:00", "17:00", "17:00", "18:00") is False


def test_the_route_answers_with_all_three(monkeypatch, db_session_factory):
    from tests.test_reply_checks import _build_client

    client = _build_client(monkeypatch, db_session_factory, "تمام")
    response = client.post("/api/study/reminders", json={
        "exam_date": "2026-12-20", "today": "2026-12-16",
        "days": ["2026-12-15", "2026-12-16"],
        "first": {"start": "16:00", "end": "17:00"},
        "second": {"start": "16:30", "end": "18:00"}})
    assert response.status_code == 200
    body = response.json()
    assert body["exam"]["days"] == 4
    assert body["streak"]["streak"] == 2
    assert body["conflict"] is True
