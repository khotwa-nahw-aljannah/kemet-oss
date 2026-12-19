"""سؤال عملة أو بنية كلمة مايتجاوبش من معرفة الموديل.

١٧ ديسمبر ٢٠٢٦: «عملة اليابان» ٢٥ عينة، ٨ غلط — سبعة تعريف دولة.
«ما جمع كلمة مستشفى؟» اتجاوب بتفكيك مخترع: «سَتَ + مِشْ + فى + حَ».
"""
import pytest

from app.brain import topic_guard as tg

CURRENCY_QUESTIONS = [
    "إيه عملة اليابان؟",
    "عملة مصر ايه",
]

MORPHOLOGY_QUESTIONS = [
    "ما جمع كلمة مستشفى؟",
    "ايه وزن كلمة استخراج؟",
]

ORDINARY = [
    "إيه عاصمة اليابان؟",
    "اشرح الانقسام الميتوزي والميوزي.",
    "المشتري أكبر كوكب ولا لأ؟",
]


@pytest.mark.parametrize("q", CURRENCY_QUESTIONS)
def test_a_currency_question_needs_a_source(q):
    assert tg.kind(q) == "currency"
    assert tg.refusal(q)


@pytest.mark.parametrize("q", MORPHOLOGY_QUESTIONS)
def test_a_morphology_question_needs_a_source(q):
    assert tg.kind(q) == "morphology"
    assert tg.refusal(q)


@pytest.mark.parametrize("q", ORDINARY)
def test_an_ordinary_question_is_not_blocked(q):
    assert tg.kind(q) == ""
    assert tg.refusal(q) == ""


def test_the_currency_refusal_does_not_name_a_price():
    line = tg.refusal("إيه عملة اليابان؟")
    assert not any(ch.isdigit() for ch in line)
