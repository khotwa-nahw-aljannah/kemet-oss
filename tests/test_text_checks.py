"""فحوص نصية — C-53 · C-767 · C-455."""
from __future__ import annotations

from app.brain import text_checks


def test_common_english_spelling_is_flagged():
    issues = text_checks.english_issues("I recieve the letter")
    assert any(issue["kind"] == "spelling" and issue["fix"] == "receive" for issue in issues)


def test_wrong_article_is_flagged():
    issues = text_checks.english_issues("He is a engineer")
    assert any(issue["kind"] == "article" for issue in issues)


def test_lowercase_sentence_start_is_flagged():
    issues = text_checks.english_issues("the book is here.")
    assert any(issue["kind"] == "capital" for issue in issues)


def test_clean_english_has_no_issues():
    assert text_checks.english_issues("The engineer received a letter.") == []


def test_a_diacritic_only_difference_is_cosmetic():
    assert text_checks.tashkeel_split("الوصالُ مكروه", "الوصال مكروه")["kind"] == "شكلي"


def test_a_different_text_is_not_called_a_diacritic_error():
    assert text_checks.tashkeel_split("الوصول مكروه", "الوصال مكروه")["kind"] == "معنوي"


def test_no_diacritics_means_no_verdict():
    assert text_checks.tashkeel_split("الوصال مكروه", "الوصال مكروه")["kind"] == "بلا تشكيل"


def test_blind_grading_needs_only_the_required_points():
    result = text_checks.blind_grade(answer="الوصال مكروه لأنه يضر بالبدن",
                                     required_points=["مكروه", "يضر بالبدن", "الدليل"])
    assert result["band"] in ("كامل", "ناقص")
    assert "الدليل" in result["missing"]


def test_the_route_answers_with_all_three_checks(monkeypatch, db_session_factory):
    from tests.test_reply_checks import _build_client

    client = _build_client(monkeypatch, db_session_factory, "تمام")
    response = client.post("/api/text/checks", json={
        "answer": "I recieve a letter", "correct": "I recieve a letter",
        "required_points": ["letter", "date"]})
    assert response.status_code == 200
    body = response.json()
    assert any(issue["kind"] == "spelling" for issue in body["english"])
    assert body["blind"]["band"] in ("ناقص", "ضعيف")
