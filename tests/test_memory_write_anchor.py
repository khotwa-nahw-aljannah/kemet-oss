"""طلب الحفظ لازم يبدأ بالكلمة: «ما تنساش تسجل الدخول» مش طلب حفظ."""
from __future__ import annotations

from kemet_ext import memory_write


def test_a_save_request_at_the_start_is_recognised():
    assert memory_write.is_save_request("احفظلي إني بحب القهوة") is True
    assert memory_write.is_save_request("من فضلك احفظ إن معادي يوم الحد") is True
    assert memory_write.is_save_request("please save that I prefer mornings") is True


def test_the_word_inside_a_sentence_is_not_a_save_request():
    assert memory_write.is_save_request("ما تنساش تسجل الدخول بكرة") is False
    assert memory_write.is_save_request("اقرأ ملف save.txt") is False
    assert memory_write.is_save_request("هو سجل الدرجات فين؟") is False


def test_the_note_keeps_its_whole_text_when_the_word_is_in_the_middle():
    note = memory_write.make_note("ما تنساش تسجل الدخول بكرة")
    assert "تسجل الدخول" in note.text
