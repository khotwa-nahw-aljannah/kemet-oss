"""خصوصية الطالب وأذوناته — G-1362 · G-1366 · G-1370 · G-1371 · C-1201 · C-1207."""
from __future__ import annotations

import pytest

from app.brain import student_privacy as privacy


def test_self_view_is_always_allowed():
    for role in ("student", "parent", "teacher", ""):
        assert privacy.can_view(role, is_self=True, field="score") is True


def test_another_students_grades_are_denied_by_default():
    assert privacy.can_view("parent", is_self=False, field="score") is False
    assert privacy.can_view("teacher", is_self=False, field="score") is False
    assert privacy.can_view("student", is_self=False, field="answers") is False


def test_a_summary_is_allowed_but_the_details_are_not():
    assert privacy.can_view("teacher", is_self=False, field="class_summary") is True
    assert privacy.can_view("teacher", is_self=False, field="answers") is False


def test_consent_opens_only_the_field_it_was_given_for():
    assert privacy.can_view("parent", is_self=False, field="attendance", consent=True) is True
    assert privacy.can_view("parent", is_self=False, field="score", consent=True) is False


def test_family_mode_hides_scores_and_mistakes():
    view = privacy.family_view({"score": 4, "weak_topics": ["نحو"], "attendance": "حاضر"})
    assert view["score"] == "مخفي في وضع العائلة"
    assert view["weak_topics"] == "مخفي في وضع العائلة"
    assert view["attendance"] == "حاضر"


def test_the_pin_is_never_stored_or_returned_in_the_clear():
    hashed = privacy.hash_pin("1234")
    assert "1234" not in hashed
    assert privacy.check_pin("1234", hashed) is True
    assert privacy.check_pin("9999", hashed) is False


def test_a_sensitive_action_without_the_pin_is_denied_loudly():
    with pytest.raises(privacy.Denied):
        privacy.require_pin("performance_history", pin_ok=False)
    privacy.require_pin("performance_history", pin_ok=True)
    privacy.require_pin("read_public", pin_ok=False)


def test_erasing_a_student_covers_every_table_that_holds_their_data():
    plan = privacy.erase_plan("owner-1")
    joined = " ".join(plan)
    for table in ("kemet_turns", "kemet_user_facts", "kemet_session_summaries",
                  "kemet_pending_questions", "kemet_learning_outcomes", "kemet_identities"):
        assert table in joined
    assert all("owner-1" in statement for statement in plan)


def test_two_owners_do_not_see_each_others_saved_style(db_session_factory):
    import asyncio

    from app.brain import assistant_memory, learning_outcomes

    async def run():
        async with db_session_factory() as session:
            await assistant_memory.ensure_tables(session)
            await learning_outcomes.remember_style(session, "owner-a", "أسلوب أ")
            await learning_outcomes.remember_style(session, "owner-b", "أسلوب ب")
            return (await learning_outcomes.stored_style(session, "owner-a"),
                    await learning_outcomes.stored_style(session, "owner-b"))

    first, second = asyncio.run(run())
    assert first == "أسلوب أ"
    assert second == "أسلوب ب"


def test_family_mode_hides_a_new_field_it_has_never_seen():
    view = privacy.family_view({"exam_average": 62, "new_score_field": 3,
                                "attendance": "حاضر", "name": "أحمد"})
    assert view["exam_average"] == "مخفي في وضع العائلة"
    assert view["new_score_field"] == "مخفي في وضع العائلة"
    assert view["attendance"] == "حاضر"
    assert view["name"] == "أحمد"


def test_doctor_routes_are_not_reachable_without_the_operator_token(monkeypatch, db_session_factory):
    from tests.test_reply_checks import _build_client

    monkeypatch.delenv("KEMET_DOCTOR_TOKEN", raising=False)
    client = _build_client(monkeypatch, db_session_factory, "تمام")
    assert client.get("/api/doctor/secrets").status_code == 404
    assert client.get("/api/doctor/processes").status_code == 404


def test_doctor_routes_reject_a_student_with_a_wrong_token(monkeypatch, db_session_factory):
    from tests.test_reply_checks import _build_client

    monkeypatch.setenv("KEMET_DOCTOR_TOKEN", "s3cret-operator-token")
    client = _build_client(monkeypatch, db_session_factory, "تمام")
    assert client.get("/api/doctor/secrets", headers={"X-Kemet-Doctor": "wrong"}).status_code == 403
    assert client.get("/api/doctor/processes").status_code == 403


def test_doctor_routes_answer_the_operator(monkeypatch, db_session_factory):
    from tests.test_reply_checks import _build_client

    monkeypatch.setenv("KEMET_DOCTOR_TOKEN", "s3cret-operator-token")
    client = _build_client(monkeypatch, db_session_factory, "تمام")
    response = client.get("/api/doctor/secrets",
                          headers={"X-Kemet-Doctor": "s3cret-operator-token"})
    assert response.status_code == 200
    assert "s3cret-operator-token" not in response.text
