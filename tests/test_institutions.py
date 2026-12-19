"""A body KEMET has not verified never reaches him."""

from __future__ import annotations

import pytest

from app import institutions


def test_the_invented_body_from_the_benchmark_is_caught():
    # The measured failure: a body that does not exist, offered as a place
    # to go and ask.
    text = (
        "يا أحمد، الصراحة مش متأكد من اسم المكتشف بالظبط. "
        "اسأل حد متخصص أو دور في مصادر علمية زي دار الإفتاء للعلوم أو مكتبة جامعية."
    )
    assert institutions.find_unknown(text)
    assert institutions.scrub(text) is None or "دار الإفتاء للعلوم" not in institutions.scrub(text)


def test_a_verified_body_survives():
    text = "راجع كتاب الفيزياء، ولو محتاج مساعدة اسأل في الأزهر الشريف."
    assert institutions.find_unknown(text) == []
    assert institutions.scrub(text) == text


def test_the_sentence_goes_and_the_rest_stays():
    text = (
        "قانون فاراداي بيقول إن القوة الدافعة المستحثة تتناسب مع معدل تغير الفيض. "
        "لو محتاج تفاصيل أكتر اسأل في مركز الأبحاث المتقدمة للعلوم."
    )
    out = institutions.scrub(text)
    assert out is not None
    assert "قانون فاراداي" in out
    assert "مركز الأبحاث" not in out


def test_a_generic_noun_is_not_a_name():
    text = "دور في مكتبة جامعية أو أي مصدر علمي موثوق."
    assert institutions.find_unknown(text) == []


def test_letter_shape_does_not_matter():
    assert institutions.find_unknown("اسأل فى جامعة القاهره") == []


def test_an_unknown_university_is_caught():
    assert institutions.find_unknown("كلم جامعة النيل الأزرق") != []


def test_nothing_left_to_send_returns_none():
    assert institutions.scrub("اسأل في دار الإفتاء للعلوم.") is None


def test_plain_text_is_untouched():
    text = "الإجابة هي 3.175 جرام من النحاس."
    assert institutions.scrub(text) == text
