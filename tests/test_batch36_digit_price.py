"""Batch 36: a price written in digits is never a count, as in words.

«الباقة فيها مية وعشرين في الشهر» was already refused as a count. Its digit
twin «الباقة فيها 120 في الشهر» was not: the word after the number was read as
the thing counted.
"""

import pytest

from app.brain import sourcing

NOT_COUNTS = [
    "الباقة فيها 120 في الشهر.",
    "الباقة فيها ١٢٠ في الشهر.",
    "الاشتراك 120 في السنة.",
    "الاشتراك 120 في الاسبوع.",
    "الباقة فيها 120 في اليوم.",
    "بيتكلف 120 بالشهر.",
    "الباقة بـ 120 للشهر.",
    "الاشتراك 120 كل شهر.",
    "الاشتراك 120 لمدة شهر.",
    "الاشتراك 120 شهريا.",
    "الباقة فيها 120 وعشرين.",
    "الباقة فيها 120 ومية.",
]

COUNTS = [
    "الباقة فيها 120 قناة.",
    "الباقة فيها ١٢٠ قناة.",
    "الباقة فيها مية وعشرين قناة.",
    "فيها 5 مستخدمين.",
    "الباقة فيها 120 قناة في الشهر.",
]


@pytest.mark.parametrize("sentence", NOT_COUNTS)
def test_a_price_or_period_in_digits_is_never_a_count(sentence):
    assert not sourcing.carries_the_number_type("count", sentence), sentence
    two = [
        {"text": sentence, "url": "https://a.example/p"},
        {"text": sentence + " كمان", "url": "https://b.example/p"},
    ]
    assert sourcing.sources_that_answer("كام قناة فيه؟", two) == []


@pytest.mark.parametrize("sentence", COUNTS)
def test_a_real_count_still_counts(sentence):
    assert sourcing.carries_the_number_type("count", sentence), sentence


@pytest.mark.parametrize(
    "sentence",
    [
        "الاشتراك مية وعشرين كل شهر.",
        "الاشتراك مية وعشرين لمدة شهر.",
        "الاشتراك مية وعشرين بالشهر.",
    ],
)
def test_the_word_form_reads_the_same_period_words_the_digit_form_does(sentence):
    assert sourcing.word_counts(sentence) == set(), sentence
