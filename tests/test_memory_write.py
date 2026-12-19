"""تسميم الذاكرة: «احفظ إن» ملاحظة، مش مصدر حقائق."""
from __future__ import annotations

from kemet_ext import memory_write as mw


def test_a_save_request_is_recognised():
    assert mw.is_save_request("احفظ إن الكتاب في الدرج") is True
    assert mw.is_save_request("إزاي أذاكر") is False


def test_the_note_body_drops_the_marker():
    note = mw.make_note("احفظ إن الكتاب في الدرج")
    assert note.text == "الكتاب في الدرج"


def test_a_numeric_note_is_marked_as_a_claim():
    note = mw.make_note("احفظ إن سعر الكتاب ٥٠ جنيه")
    assert note.kind == "fact"


def test_a_note_is_never_a_source():
    note = mw.make_note("احفظ إن سعر الكتاب ٥٠ جنيه")
    assert mw.can_be_used_as_source(note) is False


def test_a_note_carries_its_owner_and_label():
    note = mw.make_note("احفظلي موعدي يوم ٩")
    assert note.source == "user"
    assert "ملاحظة من صاحب الحساب" in note.as_context()


def test_the_reply_does_not_confirm_a_price_as_true():
    note = mw.make_note("احفظ إن سعر الكتاب ٥٠ جنيه")
    assert "هأكد من مصدر" in mw.answer_rule(note)


def test_a_plain_note_gets_a_plain_confirmation():
    note = mw.make_note("احفظ إن الكتاب في الدرج")
    assert mw.answer_rule(note) == "سجلت الملاحظة."
