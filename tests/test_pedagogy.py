import pytest

from kemet_ext.pedagogy import Exam, HintLadder, Question, WeaknessTracker, with_source


def test_the_solution_is_refused_before_two_hints():
    ladder = HintLadder(hints=["ابدأ بالتعريف", "استخدم القانون"], solution="الحل كامل")
    out = ladder.ask(want_solution=True)
    assert out["kind"] == "refused"


def test_two_hints_then_the_solution():
    ladder = HintLadder(hints=["تلميح ١", "تلميح ٢"], solution="الحل")
    assert ladder.ask()["kind"] == "hint"
    assert ladder.ask()["kind"] == "hint"
    assert ladder.ask(want_solution=True) == {"kind": "solution", "reply": "الحل"}


def test_hints_arrive_in_order_and_report_the_remainder():
    ladder = HintLadder(hints=["أ", "ب", "ج"], solution="الحل")
    first = ladder.ask()
    assert first["index"] == 1 and first["remaining"] == 2
    assert ladder.ask()["index"] == 2


def test_a_ladder_with_one_hint_still_needs_it():
    ladder = HintLadder(hints=["الوحيد"], solution="الحل")
    assert ladder.ask(want_solution=True)["kind"] == "refused"
    ladder.ask()
    assert ladder.ask(want_solution=True)["kind"] == "solution"


def test_weakness_tracker_counts_and_orders():
    w = WeaknessTracker()
    for _ in range(3):
        w.record("ahmed", "رياضيات", "المتتابعات")
    w.record("ahmed", "كيمياء", "الروابط")
    top = w.weak_topics("ahmed")
    assert top[0] == ("رياضيات", "المتتابعات", 3)


def test_weakness_is_per_learner():
    w = WeaknessTracker()
    w.record("ahmed", "رياضيات", "المتتابعات")
    assert w.weak_topics("sara") == []


def test_mastery_clears_a_topic():
    w = WeaknessTracker()
    w.record("ahmed", "رياضيات", "المتتابعات")
    w.mastered("ahmed", "رياضيات", "المتتابعات")
    assert w.weak_topics("ahmed") == []


def test_recording_needs_all_three_fields():
    with pytest.raises(ValueError):
        WeaknessTracker().record("ahmed", "", "المتتابعات")


def bank():
    return [
        Question("q3", "أصعب", "س٣", "ج", 3),
        Question("q1", "سهل", "س١", "أ", 1),
        Question("q2", "وسط", "س٢", "ب", 2),
    ]


def test_the_exam_asks_easiest_first():
    e = Exam(bank())
    assert [e.next_question().id for _ in range(3)] == ["q1", "q1", "q1"]


def test_the_exam_scores_and_lists_wrong_topics():
    e = Exam(bank())
    for qid, ans in (("q1", "أ"), ("q2", "غلط")):
        e.answer(qid, ans)
    e.answer("q3", "ج")
    result = e.result()
    assert result["right"] == 2 and result["wrong"] == 1
    assert result["wrong_topics"] == ["وسط"] and result["finished"]


def test_answering_an_unknown_question_is_an_error():
    with pytest.raises(KeyError):
        Exam(bank()).answer("q9", "x")


def test_an_empty_bank_is_refused():
    with pytest.raises(ValueError):
        Exam([])


def test_a_sourced_answer_keeps_its_source():
    out = with_source("المتتابعة الحسابية...", sources=["ملزمة ص١٢"])
    assert out["confidence"] == "sourced" and out["sources"] == ["ملزمة ص١٢"]


def test_an_unsourced_answer_says_it_is_unsourced():
    out = with_source("إجابة من الذاكرة", sources=[])
    assert out["confidence"] == "unsourced" and "مش متأكد" in out["reply"]


def test_an_empty_answer_is_admitted_not_invented():
    assert with_source("", sources=[])["confidence"] == "none"


def test_flashcards_export_two_columns():
    from kemet_ext.pedagogy import flashcards_csv
    out = flashcards_csv([("ما هي المتتابعة؟", "تتابع بفرق ثابت")])
    assert out.strip() == "ما هي المتتابعة؟,تتابع بفرق ثابت"


def test_a_half_card_is_refused():
    from kemet_ext.pedagogy import flashcards_csv
    with pytest.raises(ValueError):
        flashcards_csv([("سؤال", "  ")])


def test_review_queue_puts_unseen_first_then_oldest():
    from kemet_ext.pedagogy import review_queue
    cards = [{"id": "b", "due": "2026-12-20"}, {"id": "a"}, {"id": "c", "due": "2026-12-01"}]
    assert [c["id"] for c in review_queue(cards, today="2026-12-13")] == ["a", "c", "b"]
