"""الخطوة الجاية — G-1819 · G-167 · G-162."""
from __future__ import annotations

from app.brain import study_next


def test_each_error_kind_gets_its_own_remedial_task():
    assert "تسميع" in study_next.remedial_task("حفظ")
    assert "مثال ومقارنة" in study_next.remedial_task("فهم")
    assert "مسألة" in study_next.remedial_task("تطبيق")
    assert study_next.remedial_task("غير محدد") == ""


def test_spacing_grows_and_stops_at_the_last_step():
    assert study_next.next_review(0) == 1
    assert study_next.next_review(1) == 3
    assert study_next.next_review(99) == 16


def test_understanding_errors_come_back_sooner():
    assert study_next.next_review_for("فهم", 1)["days"] < study_next.next_review_for("حفظ", 1)["days"]


def test_the_session_summary_is_one_line_with_the_next_step():
    line = study_next.session_summary(done=6, missed=2, cause="فهم")
    assert "خلصت 6 وسيبت 2" in line
    assert "الخطوة الجاية" in line
    assert "المراجعة بعد" in line


def test_an_empty_session_has_no_summary():
    assert study_next.session_summary(done=0, missed=0) == ""


def test_the_routes_answer_with_the_plan(monkeypatch, db_session_factory):
    from tests.test_reply_checks import _build_client

    client = _build_client(monkeypatch, db_session_factory, "تمام")
    archive = client.post("/api/errors/archive", json={"records": [
        {"lesson": "الاقتران", "cause": "فهم"}, {"lesson": "النحو", "cause": "حفظ"}]})
    assert archive.status_code == 200
    assert archive.json()["review"][0]["lesson"] == "الاقتران"
    step = client.post("/api/study/next", json={"cause": "فهم", "done": 5, "missed": 2})
    assert step.status_code == 200
    assert "مثال ومقارنة" in step.json()["task"]
    assert "الخطوة الجاية" in step.json()["summary"]
