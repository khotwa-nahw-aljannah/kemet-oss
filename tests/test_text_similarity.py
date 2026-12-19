"""تشابه الإجابات لازم يشتغل على الإنجليزي كمان.

بنك المنهج فيه مواد إنجليزي (en، islen، lang2) وإجاباتها بحروف لاتينية.
التطبيع كان بيشيل كل حاجة مش عربية، فالإجابة الإنجليزية بتتطبع فاضية والأداة
بترفض المقارنة: «محتاج نصين أقارنهم» بدل ما تصحّح. الاختبار ده مكتوب قبل الإصلاح.
"""
from __future__ import annotations

import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.tool_executor import _text_similarity


def sim(first, second):
    return asyncio.run(_text_similarity({"first": first, "second": second}))["similarity"]


def test_an_english_answer_against_itself_is_a_perfect_match():
    assert sim("the past perfect tense", "the past perfect tense") == 1.0


def test_a_different_english_answer_is_not_a_perfect_match():
    assert sim("the past perfect tense", "the future continuous tense") < 1.0


def test_an_arabic_answer_still_works():
    assert sim("الخامس عشر الميلادي", "الخامس عشر الميلادي") == 1.0


def test_mixed_arabic_and_english_is_comparable():
    assert sim("the past perfect زمن", "the past perfect زمن") == 1.0


def test_an_empty_side_is_still_refused():
    try:
        sim("", "anything")
    except Exception as exc:
        assert "نصين" in str(exc)
    else:
        raise AssertionError("an empty side must be refused")


def test_arabic_indic_digits_are_not_thrown_away():
    """إجابة رقمية بالحروف الهندية (١٩٤٨) كانت بتتطبع فاضية والأداة ترفضها."""
    assert sim("١٩٤٨", "١٩٤٨") == 1.0


def test_the_same_number_in_two_scripts_matches():
    assert sim("١٩٤٨", "1948") == 1.0


def test_persian_digits_match_latin_ones():
    assert sim("۱۹۴۸", "1948") == 1.0


def test_a_greek_letter_alone_is_still_text():
    assert sim("α", "α") == 1.0


def test_a_mixed_science_term_survives_normalisation():
    assert sim("ΔH سالب", "ΔH سالب") == 1.0


def test_english_case_and_punctuation_do_not_matter():
    assert sim("The Past Perfect Tense.", "the past perfect tense") == 1.0


def test_symbols_alone_are_still_refused():
    """مفيش نص نقارنه: الرموز لوحدها مش إجابة."""
    import pytest

    from app.tool_executor import ToolError

    with pytest.raises(ToolError):
        sim("+ - = %", "+ - = %")


def test_a_decimal_point_is_part_of_the_number():
    """«0.5» و«0.05» كانوا بيتقروا نفس الأرقام (٠٫٥ تشابه)."""
    assert sim("0.5", "0.5") == 1.0
    assert sim("0.5", "0.05") < 0.5
    assert sim("0.05", "0.05") == 1.0


def test_numbers_that_differ_by_a_digit_do_not_match():
    assert sim("١٨٨١", "١٨٨٢") < 0.5
    assert sim("نيوتن", "كجم") < 0.5
    assert sim("α", "β") < 0.5
