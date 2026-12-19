"""قراءات الأداء — تقدير بلا وعد · خارج المنهج · أضعف مادة."""
from __future__ import annotations

from app.brain import study_insights


def test_a_score_estimate_is_a_band_not_a_promise():
    result = study_insights.score_estimate(8, 10)
    assert result["band"] == "قوي"
    assert result["share"] == 0.8
    assert "مش وعد" in result["note"]


def test_no_result_gives_an_unknown_band():
    assert study_insights.score_estimate(0, 0)["band"] == "غير معروف"


def test_a_topic_in_the_index_says_where_it_is():
    result = study_insights.in_syllabus("ازاي أحسب الرقم الهيدروجيني pH")
    assert result["state"] == "في المنهج"
    assert result["page"]


def test_a_topic_outside_the_index_is_said_plainly():
    result = study_insights.in_syllabus("zzz qqq xxx")
    assert result["state"] == "مش في الفهرس"


def test_the_weakest_subject_comes_from_weighted_errors():
    records = [{"lesson": "الاقتران", "cause": "فهم"},
               {"lesson": "الاقتران", "cause": "فهم"},
               {"lesson": "النحو", "cause": "حفظ"}]
    result = study_insights.weakest_subject(records)
    assert result["subject"]
    assert result["weight"] > 0


def test_the_route_answers_with_all_three_readings(monkeypatch, db_session_factory):
    from tests.test_reply_checks import _build_client

    client = _build_client(monkeypatch, db_session_factory, "تمام")
    response = client.post("/api/study/insights", json={
        "correct": 7, "total": 10, "topic": "ازاي أحسب الرقم الهيدروجيني pH",
        "records": [{"lesson": "الاقتران", "cause": "فهم"}]})
    assert response.status_code == 200
    body = response.json()
    assert body["estimate"]["band"] == "متوسط"
    assert body["syllabus"]["state"] == "في المنهج"
    assert body["weakest"]["weight"] > 0
