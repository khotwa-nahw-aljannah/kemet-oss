"""«حج» جوه «أحجز»: الصفة المنهجية مايجيش من بادئة.

١٧ ديسمبر ٢٠٢٦ — «إزاي أحجز تذكرة قطار من دمياط للقاهرة؟» اتصنّف فقه،
والموديل بدأ رده بـ«مش لاقي ده فيالمنهج مش من المنهج: ادخل موقع القطار».
"""
import pytest

from app.brain import rag_chat

NOT_FIQH = [
    "إزاي أحجز تذكرة قطار من دمياط للقاهرة؟",
    "إزاي أحجز موعد في المستشفى؟",
    "إيه حجة الطالب في المناقشة؟",
]

FIQH = [
    "إزاي أحج؟",
    "إزاي أحج مع أهلي؟",
    "إيه حكم الطلاق بالثلاثة مرة واحدة؟",
    "أحكام الصيام",
    "الحج فرض",
]


@pytest.mark.parametrize("question", NOT_FIQH)
def test_a_booking_is_not_a_fiqh_question(question):
    assert rag_chat.is_fiqh_question(question) is False, question
    assert rag_chat.answer_mode(question, []) == "general", question


@pytest.mark.parametrize("question", FIQH)
def test_the_fiqh_questions_are_still_fiqh(question):
    assert rag_chat.is_fiqh_question(question) is True, question
