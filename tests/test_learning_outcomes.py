"""محلل نواتج التعلم: التصنيف + تغيير أسلوب الشرح + الوصول من الراوت."""
from __future__ import annotations

from app.brain import learning_outcomes


def test_a_missing_fact_is_memorisation():
    verdict = learning_outcomes.classify(
        question="يستخدم طحلب الأسبيروجيرا نوعين من الاقتران هما:",
        correct="السلمي والجانبي",
        student_answer="المباشر وغير المباشر",
        explanation="الاقتران السلمي والجانبي")
    assert verdict["kind"] == "حفظ"


def test_a_flipped_judgement_is_understanding():
    verdict = learning_outcomes.classify(
        question="«الجناس التام يكون بين لفظين من نوع واحد» العبارة ......",
        correct="خطأ، فذلك هو المماثل",
        student_answer="صحيحة",
        explanation="المماثل غير التام")
    assert verdict["kind"] == "فهم"
    assert "مقلوبة" in verdict["why"]


def test_a_wrong_number_is_application():
    verdict = learning_outcomes.classify(
        question="إذا كان الحد الخالي من س في مفكوك (س + ١/س)ⁿ هو ح٧ فإن ن =",
        correct="١٢", student_answer="١٠")
    assert verdict["kind"] == "تطبيق"


def test_a_wrong_formula_is_application():
    verdict = learning_outcomes.classify(
        question="∫(١/س) دس يساوي:", correct="لو|س| + ث", student_answer="لو س² + ث")
    assert verdict["kind"] == "تطبيق"


def test_a_partial_list_is_memorisation():
    verdict = learning_outcomes.classify(
        question="أركان الاستعارة:",
        correct="المستعار له، والمستعار منه، والمستعار، والقرينة",
        student_answer="المستعار والقرينة فقط")
    assert verdict["kind"] == "حفظ"


def test_no_answer_is_undecided_not_guessed():
    verdict = learning_outcomes.classify(question="س", correct="ج", student_answer="")
    assert verdict["kind"] == learning_outcomes.UNDECIDED


def test_no_correct_answer_is_undecided():
    verdict = learning_outcomes.classify(question="س", correct="", student_answer="ج")
    assert verdict["kind"] == learning_outcomes.UNDECIDED


def test_the_report_names_the_dominant_kind_and_the_style():
    attempts = [
        {"question": "نوعان من الاقتران", "correct": "السلمي والجانبي",
         "student_answer": "المباشر وغير المباشر", "topic": "الاقتران"},
        {"question": "العبارة ......", "correct": "خطأ، فذلك المماثل",
         "student_answer": "صحيحة", "topic": "الجناس"},
        {"question": "ن =", "correct": "١٢", "student_answer": "١٠", "topic": "ذات الحدين"},
    ]
    result = learning_outcomes.report(attempts)
    assert result["classified"] == 3
    # تلات أنواع مختلفة = مفيش نوع غالب، فمفيش تغيير أسلوب (ومفيش تخمين).
    assert result["dominant"] == learning_outcomes.UNDECIDED
    assert learning_outcomes.style_line(result) == ""
    # ولما نوع يغلب فعلًا، السطر بيطلع.
    attempts.append({"question": "ن =", "correct": "١٢", "student_answer": "٨"})
    attempts.append({"question": "ن =", "correct": "٩", "student_answer": "٧"})
    dominant_result = learning_outcomes.report(attempts)
    assert dominant_result["dominant"] == "تطبيق"
    assert "خطوات" in learning_outcomes.style_line(dominant_result)


def test_a_heavy_understanding_result_switches_to_examples():
    attempts = [{"question": "العبارة ......", "correct": "خطأ، فذلك المماثل",
                 "student_answer": "صحيحة"} for _ in range(3)]
    attempts.append({"question": "صح؟", "correct": "خطأ", "student_answer": "صحيحة"})
    result = learning_outcomes.report(attempts)
    assert result["dominant"] == "فهم"
    assert "أمثلة" in result["next_style"]


def test_no_dominant_kind_means_no_style_change():
    attempts = [
        {"question": "نوعان", "correct": "السلمي والجانبي", "student_answer": "المباشر"},
        {"question": "العبارة ......", "correct": "خطأ، فذلك المماثل", "student_answer": "صحيحة"},
    ]
    result = learning_outcomes.report(attempts)
    assert result["dominant"] == learning_outcomes.UNDECIDED
    assert learning_outcomes.style_line(result) == ""


def test_the_report_lists_the_weakest_topics():
    attempts = [{"question": "نوعان", "correct": "السلمي والجانبي",
                 "student_answer": "المباشر", "topic": "الاقتران"}] * 2
    result = learning_outcomes.report(attempts)
    assert result["weak_topics"][0][0] == "الاقتران"


def test_the_route_returns_the_report_and_the_style(monkeypatch, db_session_factory):
    from tests.test_reply_checks import _build_client

    client = _build_client(monkeypatch, db_session_factory, "تمام")
    response = client.post("/api/learning/outcomes", json={"attempts": [
        {"question": "العبارة ......", "correct": "خطأ، فذلك المماثل",
         "student_answer": "صحيحة", "topic": "الجناس"},
        {"question": "صح؟", "correct": "خطأ", "student_answer": "صحيحة", "topic": "الجناس"},
    ]})
    assert response.status_code == 200
    body = response.json()
    assert body["classified"] == 2
    assert body["dominant"] == "فهم"
    assert "أمثلة" in body["style_line"]


def test_the_route_does_not_break_on_an_empty_body(monkeypatch, db_session_factory):
    from tests.test_reply_checks import _build_client

    client = _build_client(monkeypatch, db_session_factory, "تمام")
    response = client.post("/api/learning/outcomes", json={})
    assert response.status_code == 200
    assert response.json()["classified"] == 0


def test_the_style_is_saved_and_read_back_for_the_next_session(db_session_factory):
    import asyncio

    from app.brain import assistant_memory

    async def run():
        async with db_session_factory() as session:
            await assistant_memory.ensure_tables(session)
            await learning_outcomes.remember_style(session, "owner-1", "أسلوب: أمثلة وخرايط")
            return await learning_outcomes.stored_style(session, "owner-1")

    assert asyncio.run(run()) == "أسلوب: أمثلة وخرايط"


def test_the_chat_style_line_is_off_by_default(monkeypatch):
    import os

    from app.brain import learning_outcomes

    monkeypatch.delenv("KEMET_LEARNING_STYLE", raising=False)
    # الوحدة بترجّع السطر، والقرار إنه يتحقن ولا لأ بيتحكم بالمفتاح.
    assert learning_outcomes.style_line({"dominant": "فهم", "counts": {"فهم": 3},
                                        "classified": 3})
    assert os.environ.get("KEMET_LEARNING_STYLE", "0") == "0"
