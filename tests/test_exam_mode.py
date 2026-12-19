"""وضع الامتحان — C-624 · C-626 · G-1819."""
from __future__ import annotations

from app.brain import exam_mode


def test_the_time_is_split_with_a_review_reserve():
    plan = exam_mode.time_split(90, 40)
    assert plan["reserve"] == 13
    assert plan["per_question"] > 1
    assert "للمراجعة" in plan["note"]


def test_missing_input_gives_a_clear_note_not_a_crash():
    assert exam_mode.time_split(0, 0)["per_question"] == 0.0


def test_sure_and_high_mark_questions_come_first():
    items = [{"id": "c", "sure": False, "marks": 10},
             {"id": "a", "sure": True, "marks": 2},
             {"id": "b", "sure": True, "marks": 8}]
    assert [item["id"] for item in exam_mode.order_by_value(items)] == ["b", "a", "c"]


def test_too_many_mistakes_means_back_to_basics():
    result = exam_mode.mistake_limit(6, 10)
    assert result["share"] == 0.6
    assert "للأساسيات" in result["advice"]


def test_few_mistakes_gets_no_advice():
    assert exam_mode.mistake_limit(1, 10)["advice"] == ""


def test_the_route_answers_with_the_exam_plan(monkeypatch, db_session_factory):
    from tests.test_reply_checks import _build_client

    client = _build_client(monkeypatch, db_session_factory, "تمام")
    response = client.post("/api/exam/plan", json={"minutes": 90, "questions": 40,
                                                   "wrong": 5, "total": 10})
    assert response.status_code == 200
    body = response.json()
    assert body["time"]["reserve"] == 13
    assert "للأساسيات" in body["mistakes"]["advice"]
