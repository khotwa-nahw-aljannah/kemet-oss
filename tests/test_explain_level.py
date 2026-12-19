"""مستوى الشرح — G-1565 · G-1558 · G-1571 · G-1577."""
from __future__ import annotations

from app.brain import explain_level


def test_a_brief_request_gets_a_short_answer_line():
    assert explain_level.level_of("باختصار الجواب بس") == "سطر"
    assert "سطر أو اتنين" in explain_level.hint_for("باختصار")


def test_a_step_request_gets_numbered_steps():
    assert explain_level.level_of("مش فاهم، اشرح لي خطوة بخطوة") == "خطوات"
    assert "خطوة مرقّمة" in explain_level.hint_for("مش فاهم")


def test_a_deep_request_starts_from_the_basics():
    assert explain_level.level_of("اشرح بالتفصيل من الأول") == "تفصيل"
    assert "من الأساسيات" in explain_level.hint_for("بالتفصيل")


def test_an_ordinary_question_gets_no_line():
    assert explain_level.level_of("إعراب: جاء الطالب") == "افتراضي"
    assert explain_level.hint_for("إعراب: جاء الطالب") == ""


def test_the_question_wording_sets_the_level_for_academic_questions():
    assert explain_level.level_of_question("علل: لماذا يحرم الوصال؟") == "تفصيل"
    assert explain_level.level_of_question("احسب قيمة س") == "خطوات"
    assert explain_level.level_of_question("ما عاصمة مصر؟") == "افتراضي"


def test_end_to_end_a_brief_request_does_not_break_the_reply(monkeypatch, db_session_factory):
    from tests.test_reply_checks import _build_client

    client = _build_client(monkeypatch, db_session_factory, "الوصال مكروه.")
    response = client.post("/api/chat/stream", json={"message": "باختصار حكم الوصال؟"})
    assert response.status_code == 200
