"""نوع الدرس: نص يُحفظ ولا فكرة تُفهم — G-45 · G-33."""
from __future__ import annotations

from app.brain import lesson_kind


def test_a_verbatim_answer_is_marked_as_text():
    assert lesson_kind.kind_of_answer("المستعار له، والمستعار منه، والمستعار، والقرينة") == "نص"


def test_a_reasoning_answer_is_marked_as_idea():
    assert lesson_kind.kind_of_answer("لأن الوصال يضر بالبدن ويقطع عن العبادة") == "فكرة"


def test_an_empty_answer_is_undecided():
    assert lesson_kind.kind_of_answer("") == "غير محدد"


def test_a_text_lesson_gets_memorisation_advice():
    result = lesson_kind.kind_of_lesson(["أركان الصلاة، شروطها، أنواعها",
                                         "قال رسول الله ﷺ كذا", "التعريف: هو كذا"])
    assert result["kind"] == "نص"
    assert "احفظه نصًا" in lesson_kind.study_hint(result)


def test_an_idea_lesson_gets_example_advice():
    result = lesson_kind.kind_of_lesson(["لأن الضوء ضروري", "بسبب نقص الماء",
                                         "الفرق بين الحالتين لذلك"])
    assert result["kind"] == "فكرة"
    assert "سؤال «ليه»" in lesson_kind.study_hint(result)


def test_a_mixed_lesson_says_so_instead_of_forcing_one_side():
    result = lesson_kind.kind_of_lesson(["لأن السبب كذا", "أركان الوضوء وشروطه وأنواعه"])
    assert result["kind"] == "مختلط"
    assert "اقسمه نصين" in lesson_kind.study_hint(result)


def test_no_answers_means_no_advice():
    result = lesson_kind.kind_of_lesson([])
    assert result["kind"] == "غير محدد"
    assert lesson_kind.study_hint(result) == ""


def test_the_question_wording_decides_when_the_answer_is_short():
    assert lesson_kind.kind_of_item("اذكر أركان الوضوء", "أربعة") == "نص"
    assert lesson_kind.kind_of_item("علل: لماذا يحرم الوصال؟", "لأنه يضر") == "فكرة"


def test_a_lesson_from_real_pairs_is_classified():
    items = [("اذكر أركان الصلاة", "تكبيرة"), ("عدد شروط الصحة", "ثلاثة"),
             ("عرف الوضوء", "استعمال الماء")]
    assert lesson_kind.kind_of_lesson(items)["kind"] == "نص"


def test_the_route_answers_with_the_kind_and_the_hint(monkeypatch, db_session_factory):
    from tests.test_reply_checks import _build_client

    client = _build_client(monkeypatch, db_session_factory, "تمام")
    response = client.post("/api/lesson/kind", json={"items": [
        {"question": "اذكر أركان الصلاة", "answer": "تكبيرة"},
        {"question": "عدد الشروط", "answer": "ثلاثة"},
    ]})
    assert response.status_code == 200
    body = response.json()
    assert body["kind"] == "نص"
    assert "احفظه نصًا" in body["hint"]


def test_the_route_does_not_break_on_an_empty_body(monkeypatch, db_session_factory):
    from tests.test_reply_checks import _build_client

    client = _build_client(monkeypatch, db_session_factory, "تمام")
    response = client.post("/api/lesson/kind", json={})
    assert response.status_code == 200
    assert response.json()["kind"] == "غير محدد"
    assert response.json()["hint"] == ""
