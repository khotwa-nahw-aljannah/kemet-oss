"""خطة المراجعة اليومية."""
from __future__ import annotations

from app.brain import revision_plan


def test_the_day_is_split_over_the_lessons():
    plan = revision_plan.day_plan(100, ["نحو", "فقه"])
    assert len(plan) == 2
    assert sum(item["minutes"] for item in plan) == 100
    assert all(item["blocks"] >= 1 for item in plan)


def test_too_little_time_says_start_with_the_first_lesson():
    plan = revision_plan.day_plan(5, ["نحو", "فقه", "بلاغة"])
    assert len(plan) == 1
    assert "ابدأ بالأول" in plan[0]["note"]


def test_no_input_gives_no_plan():
    assert revision_plan.day_plan(0, []) == []


def test_the_weekend_list_only_has_repeated_mistakes():
    records = [{"lesson": "نحو"}, {"lesson": "نحو"}, {"lesson": "فقه"}]
    assert revision_plan.weekend_list(records) == ["نحو"]


def test_catching_up_spreads_the_load_instead_of_doubling():
    result = revision_plan.catch_up(3, 60)
    assert result["days"] == 3
    assert result["extra_minutes"] <= 30
    assert "بدل" in result["note"]


def test_no_missed_days_means_no_catch_up():
    assert revision_plan.catch_up(0, 60)["note"] == ""


def test_the_route_answers_with_the_plan(monkeypatch, db_session_factory):
    from tests.test_reply_checks import _build_client

    client = _build_client(monkeypatch, db_session_factory, "تمام")
    response = client.post("/api/revision/plan", json={
        "minutes": 100, "lessons": ["نحو", "فقه"], "missed_days": 2, "daily_minutes": 60,
        "records": [{"lesson": "نحو"}, {"lesson": "نحو"}]})
    assert response.status_code == 200
    body = response.json()
    assert len(body["day"]) == 2
    assert body["weekend"] == ["نحو"]
    assert body["catch_up"]["days"] == 2
