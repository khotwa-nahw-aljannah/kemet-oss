"""التصحيح: درجة من نموذج، إجابة ناقصة، دفتر أخطاء بموافقة."""
from __future__ import annotations

import pytest

from kemet_ext import correction as co

MODEL = co.Model(
    question="اذكر أركان الإسلام",
    points=(co.Point("الشهادتان", 2, ("الشهادتان", "الشهادة")),
            co.Point("الصلاة", 2, ("الصلاة",)),
            co.Point("الزكاة", 2, ("الزكاة",)),
            co.Point("الصوم", 2, ("الصوم", "الصيام")),
            co.Point("الحج", 2, ("الحج",))),
    source="كتاب التوحيد، ص ٢٠",
)


def test_a_full_answer_gets_the_full_score():
    out = co.grade(MODEL, "الشهادتان والصلاة والزكاة والصوم والحج")
    assert out["score"] == out["total"] == 10


def test_a_partial_answer_gets_partial_credit():
    out = co.grade(MODEL, "الشهادتان والصلاة")
    assert 0 < out["score"] < out["total"]
    assert "الزكاة" in " ".join(out["missing"])


def test_an_empty_answer_scores_zero_and_says_why():
    out = co.grade(MODEL, "  ")
    assert out["score"] == 0 and out["note"] == "مفيش إجابة"


def test_an_unsourced_model_is_labelled_advisory():
    model = co.Model("سؤال", (co.Point("نقطة", 1, ("نقطة",)),))
    assert co.grade(model, "نقطة")["sourced"] is False
    assert "استرشادية" in co.grade(model, "نقطة")["note"]


def test_the_answer_is_split_into_claims():
    claims = co.claim_court("الصلاة فرض. عدد الصلوات 5. الحج مرة في العمر.")
    assert len(claims) == 3
    assert any("رقم" in c["kind"] for c in claims)


def test_the_checklist_is_short_and_concrete():
    checklist = co.pre_submit_checklist()
    assert 3 <= len(checklist) <= 7


def test_a_partial_answer_gets_advice_not_zero():
    out = co.partial_credit("الصلاة", MODEL)
    assert "واخد" in out["advice"]


def test_the_error_book_needs_consent():
    book = co.ErrorBook()
    mistake = co.Mistake("سؤال", "النحو")
    with pytest.raises(PermissionError):
        book.add(mistake, consent=False)
    assert book.add(mistake, consent=True) is True


def test_weak_topics_are_ranked():
    book = co.ErrorBook()
    for topic in ("النحو", "النحو", "الصرف"):
        book.add(co.Mistake("س", topic), consent=True)
    assert book.weak_topics()[0] == ("النحو", 2)


def test_a_mistake_becomes_a_practice_question():
    text = co.ErrorBook().practice_question(co.Mistake("إعراب الجملة", "النحو"))
    assert "سؤال تدريب" in text


def test_two_answers_show_the_gap():
    out = co.two_answers(MODEL)
    assert len(out["accepted"]) < len(out["excellent"])


def test_distractors_are_explained():
    out = co.eliminate_distractors("كم عدد الصلوات؟", ["5", "3", "7"], "5")
    assert out["key"] == "5"
    assert all(item["why"] for item in out["options"])


def test_the_limits_are_written():
    assert "استرشادية" in co.limits()["model"]
