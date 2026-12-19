"""Batch 37: «فيها قناتين» states a count, so the pre-filter must not drop it.

The dual is how Arabic says two. The pre-filter asked for a digit or a number
word and refused the sentence before the count rule was ever consulted.
"""

import pytest

from app.brain import sourcing


@pytest.mark.parametrize(
    "sentence",
    [
        "الباقة فيها قناتين.",
        "الباقة فيها القناتين دول.",
        "الباقة فيها حاجتين.",
    ],
)
def test_a_dual_is_a_count_like_the_digit_form(sentence):
    assert any(num == "2" for num, _ in sourcing.word_counts(sentence)), sentence
    assert sourcing.carries_the_number_type("count", sentence), sentence
    two = [
        {"text": sentence, "url": "https://a.example/p"},
        {"text": sentence + " كمان", "url": "https://b.example/p"},
    ]
    assert len(sourcing.sources_that_answer("كام قناة فيه؟", two)) == 2


def test_the_dual_and_the_digit_state_the_same_figure():
    assert sourcing.figures_of("الباقة فيها قناتين.") == sourcing.figures_of(
        "الباقة فيها 2 قناة."
    )


@pytest.mark.parametrize(
    "sentence",
    [
        "الاشتراك سنتين.",
        "الباقة بستين جنيه.",
        "الباقة بميتين جنيه.",
        "الباقة فيها ستين قناة.",
        "الاشتراك فيه تين.",
    ],
)
def test_a_word_that_only_ends_like_a_dual_is_not_one(sentence):
    assert ("2", "قناه") not in sourcing.word_counts(sentence)
    assert not any(num == "2" for num, _ in sourcing.word_counts(sentence)), sentence
