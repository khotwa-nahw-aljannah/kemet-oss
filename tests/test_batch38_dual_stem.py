"""Batch 38: the dual rule reads a noun's dual, not any word ending in «تين».

«ملفتين» (an adjective plural), «بيتين» and «الوقتين» (masculine duals whose
ت belongs to the stem) were read as two of a thing, which made a sentence with
no count in it eligible to answer a «كام قناة» question.
"""

import pytest

from app.brain import sourcing


def _two(sentence):
    return [num for num, _unit in sourcing.word_counts(sentence) if num == "2"]


@pytest.mark.parametrize("word", ["ملفتين", "الملفتين", "بيتين", "الوقتين"])
def test_a_word_that_only_ends_in_teen_is_not_a_dual(word):
    sentence = f"الباقة فيها {word} كمان."
    assert _two(sentence) == [], word
    assert not sourcing.carries_the_number_type("count", sentence), word
    candidates = [
        {"text": sentence, "url": "https://a.example/p"},
        {"text": sentence + " تاني", "url": "https://b.example/p"},
    ]
    assert sourcing.sources_that_answer("كام قناة فيه؟", candidates) == [], word


@pytest.mark.parametrize(
    "word",
    ["كلمتين", "حاجتين", "نقطتين", "مشكلتين", "مؤسستين", "قناتين", "القناتين"],
)
def test_a_noun_in_the_dual_still_reads(word):
    sentence = f"الباقة فيها {word} كمان."
    assert _two(sentence) == ["2"], word
    assert sourcing.carries_the_number_type("count", sentence), word


@pytest.mark.parametrize("word", ["ستين", "ميتين", "تلاتين", "عشرين", "تين", "سنتين", "باقتين"])
def test_the_words_batch_37_kept_out_stay_out(word):
    assert _two(f"الباقة فيها {word}.") == [], word


def test_an_hour_dual_is_two_hours_as_the_digit_form_is():
    assert sourcing.figures_of("الدورة ساعتين.") == sourcing.figures_of("الدورة 2 ساعة.")


def test_the_masculine_dual_is_a_declared_limit_not_a_match():
    # «2 جهاز» counts and «جهازين» does not, on purpose: reading a plural as a
    # dual is the worse mistake. If this ever changes it must be a decision.
    assert sourcing.carries_the_number_type("count", "الباقة فيها 2 جهاز.")
    assert _two("الباقة فيها جهازين.") == []
