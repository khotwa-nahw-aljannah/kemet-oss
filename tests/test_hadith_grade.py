"""درجة الحديث: ممنوع حكم بلا مصدر."""
from __future__ import annotations

from app.brain import hadith_grade


def test_a_grade_with_a_source_passes():
    assert hadith_grade.check("حديث صحيح رواه البخاري")["state"] == "مسموح"


def test_a_grade_without_a_source_is_flagged():
    result = hadith_grade.check("الحديث ده صحيح")
    assert result["state"] == "محتاج مصدر"
    assert "راوٍ" in result["note"]


def test_a_book_name_is_not_a_grade():
    assert hadith_grade.check("ورد في صحيح البخاري أن النبي صلى الله عليه وسلم قال")["state"] != "محتاج مصدر"


def test_a_hadith_without_a_grade_gets_no_intervention():
    assert hadith_grade.check("قال رسول الله ﷺ: «لا تواصلوا»")["state"] == "بلا حكم"


def test_a_plain_question_is_not_a_hadith():
    assert hadith_grade.check("إعراب: جاء الطالب")["state"] == "مش حديث"


def test_the_hint_only_fires_for_a_missing_source():
    assert "ماتأكدش الحكم" in hadith_grade.hint_for("الحديث ده ضعيف")
    assert hadith_grade.hint_for("حديث صحيح رواه مسلم") == ""


def test_end_to_end_a_grade_without_a_source_reaches_the_student(monkeypatch, db_session_factory):
    from tests.test_reply_checks import _build_client

    client = _build_client(monkeypatch, db_session_factory, "الحديث ده صحيح في فضل الصيام.")
    response = client.post("/api/chat/stream", json={"message": "فضل الصيام في الحديث؟"})
    assert response.status_code == 200
    assert "ماتأكدش" in response.text or "محتاج مصدر" in response.text


def test_end_to_end_a_grade_with_a_source_gets_no_note(monkeypatch, db_session_factory):
    from tests.test_reply_checks import _build_client

    client = _build_client(monkeypatch, db_session_factory,
                           "الحديث صحيح رواه البخاري في فضل الصيام.")
    response = client.post("/api/chat/stream", json={"message": "فضل الصيام في الحديث؟"})
    assert response.status_code == 200
    assert "ماتأكدش" not in response.text
