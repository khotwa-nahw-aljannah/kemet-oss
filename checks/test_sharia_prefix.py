"""«إزاي أحج» لازم تلتقط الحج، ماتلتقطش «أحجز».

١٧ ديسمبر ٢٠٢٦ — قياس حي: «إزاي أحجز تذكرة قطار من دمياط للقاهرة؟» ردّ
«السؤال ده في مادة شرعية… مش هخمّن في الدين». النمط كان `إزاي أحج` بلا قيد
بعد الفعل، فـ«أحجز» بتدخل معاه.
"""
import pytest

from app.brain import sharia_gate

NOT_RELIGIOUS = [
    "إزاي أحجز تذكرة قطار من دمياط للقاهرة؟",
    "إزاي أحجز موعد في المستشفى؟",
    "إزاي أحجز غرفة في فندق؟",
]

RELIGIOUS = [
    "إزاي أحج؟",
    "إزاي أحج مع أهلي؟",
    "إزاي أصلي في الشغل؟",
    "إزاي أتوضأ صح؟",
]


@pytest.mark.parametrize("question", NOT_RELIGIOUS)
def test_a_booking_question_is_not_a_religious_question(question):
    assert sharia_gate.classify(question, None).get("religious") is not True, question


@pytest.mark.parametrize("question", RELIGIOUS)
def test_the_worship_questions_are_still_caught(question):
    """الاتجاه التاني: لو الوسّعنا القيد زيادة، الحج والصلاة بيعدّوا."""
    assert sharia_gate.classify(question, None).get("religious") is True, question
