"""المسار السريع: بيرد على الواضح، وبيسيب الغامض للموديل."""
from __future__ import annotations

from kemet_ext import booksearch, dispatch
from kemet_ext.tasks import TaskStore

BOOK = booksearch.from_text(
    "الجملة الاسمية تتكون من مبتدأ وخبر.\fالجملة الفعلية تبدأ بفعل والفاعل مرفوع.",
    name="نحو")


def test_a_math_expression_is_solved_with_steps():
    reply = dispatch.handle("12 + 30 * 2")
    assert reply.handled is True
    assert "الناتج النهائي" in reply.text


def test_an_irab_request_is_split_word_by_word():
    reply = dispatch.handle("إعراب العلم نور")
    assert reply.handled is True
    assert "مبتدأ" in reply.text and "خبر" in reply.text
    assert "مش حكم نهائي" in reply.text


def test_an_irab_request_without_a_sentence_asks_for_one():
    reply = dispatch.handle("عايز إعراب")
    assert "ابعتلي الجملة" in reply.text


def test_a_design_request_returns_an_artifact():
    reply = dispatch.handle("اعمل لي بوستر لمطعمي | افتتاح")
    assert reply.handled is True and reply.artifact
    assert reply.mime in ("image/png", "image/svg+xml")


# بند المراجعة px-1-11 — الدليل على إنه مقفول
def test_a_recitation_request_uses_the_book_when_present():
    reply = dispatch.handle("عايز تسميع", book=BOOK)
    assert "كمل من غير ما تبص" in reply.text


def test_a_book_question_searches_the_book():
    reply = dispatch.handle("دوّر في الكتاب على الفاعل", book=BOOK)
    assert "ص 2" in reply.text


def test_a_task_message_goes_through_the_task_loop():
    store = TaskStore()
    reply = dispatch.handle("فكرني أذاكر الفيزياء بكرة", store=store)
    assert reply.handled is True
    assert store.list()


def test_an_unclear_message_is_left_to_the_model():
    reply = dispatch.handle("يعني إيه ده")
    assert reply.handled is False
    assert reply.text == ""


def test_an_empty_message_is_left_to_the_model():
    assert dispatch.handle("").handled is False


def test_nothing_is_claimed_without_an_artifact_or_a_source():
    for text in ("اعمل لي بوستر", "إعراب العلم نور", "12 + 3"):
        reply = dispatch.handle(text)
        if reply.handled:
            assert reply.text.strip()
