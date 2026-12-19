"""تنسيق الرد — أرقام عربية · خطوات · مصطلحات."""
from __future__ import annotations

from app.brain import reply_format


def test_latin_digits_in_an_arabic_reply_are_flagged():
    assert reply_format.needs_arabic_digits("الدرس فيه 3 نقاط") is True
    assert reply_format.arabic_digits("الدرس فيه 3 نقاط") == "الدرس فيه ٣ نقاط"


def test_a_pure_english_reply_is_not_flagged_for_digits():
    assert reply_format.needs_arabic_digits("Lesson 3 has 4 points") is False


def test_prose_steps_are_flagged():
    assert reply_format.prose_steps("1. اقرأ 2. اكتب 3. راجع") is True


def test_newlines_are_already_bullets():
    assert reply_format.prose_steps("1. اقرأ\n2. اكتب") is False


def test_a_bare_english_term_is_flagged_but_a_glossed_one_is_not():
    assert reply_format.bare_terms("استخدم Pearson correlation") == ["Pearson", "correlation"]
    assert reply_format.bare_terms("معامل الارتباط (correlation)") == []


def test_a_clean_reply_has_no_notes():
    assert reply_format.notes("الوصال مكروه عند الشافعية.") == []


def test_math_digits_are_not_a_latin_digits_note():
    """أرقام المعادلة لاتينية بطبيعتها — مش ملاحظة تنسيق.

    اتشافت في ٤ ردود من ٥ في ١٦ ديسمبر ٢٠٢٦: الرد كان فيه \\(\\frac{9}{4}\\)
    فطلع «حوّلها لعربي» وهو مش مطلوب.
    """
    from app.brain import reply_format

    assert reply_format.needs_arabic_digits("النسبة = \\(\\frac{9}{4}\\) فقط") is False
    assert reply_format.needs_arabic_digits("النسبة = \\(\\frac{9}{4}\\) وعددها 22") is True
