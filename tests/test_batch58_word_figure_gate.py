"""Batch 58: a source sentence written in number words counts as a figure.

The candidate gate kept a sentence only when it held a digit or a number word
glued to a unit noun, so «الاشتراك مية وعشرين في الشهر» carried no figure at
all and the source that states the price was thrown away before it could
answer. The gate now reads the sentence with the grammar reader, which reads
the whole phrase and counts only the HARD tier, and with the dual reader
beside it, because «قناتين» is one figure the grammar reader does not read.

SOFT figures stay out: «في تلات حاجات كده» is background, not a claim.
"""

import pytest

from app.brain import sourcing


HARD_SENTENCES = (
    "الاشتراك مية وعشرين في الشهر.",
    "الاشتراك مية وعشرين كل شهر.",
    "الاشتراك مية وعشرين بالشهر.",
    "الاشتراك مية وعشرين لمدة شهر.",
    "الاشتراك مية وعشرين في الشهر كمان.",
    "بيتكلف مية وعشرين في الشهر.",
    "الباقة فيها مية وعشرين قناة.",
)

SOFT_SENTENCES = (
    "في تلات حاجات كده.",
    "الاشتراك في الشهر.",
    "الموضوع ده بسيط خالص.",
)


@pytest.mark.parametrize("text", HARD_SENTENCES)
def test_a_word_price_sentence_carries_a_figure(text):
    assert sourcing.carries_a_word_figure(text) is True, text


@pytest.mark.parametrize("text", SOFT_SENTENCES)
def test_a_soft_sentence_carries_no_figure(text):
    assert sourcing.carries_a_word_figure(text) is False, text


def test_the_dual_still_reads():
    # «قناتين» is 2 قناة, and the grammar reader does not read a dual.
    assert sourcing.carries_a_word_figure("الباقة فيها قناتين.") is True


def test_a_digit_sentence_still_reaches_the_gate():
    # The gate keeps a digit sentence on has_digit alone; the word reader is
    # only for sentences that hold no digit at all.
    assert sourcing.has_digit("الاشتراك 120 جنيه في الشهر.") is True


def test_the_pair_reader_keeps_both():
    # figures_of is the digit reply's pair support, and it keeps both readers:
    # the dual because the grammar reader cannot read «قناتين», and the plain
    # word count because test_batch36_digit_price depends on «مية وعشرين قناة»
    # supporting «120 قناة». Batch 58 does not touch it.
    assert ("2", "قناه") in sourcing.figures_of("الباقة فيها قناتين.")
    assert ("120", "قناه") in sourcing.figures_of("الباقة فيها مية وعشرين قناة.")
