"""Batch 59: a price written in words is a price.

«الاشتراك مية وعشرين جنيه في الشهر» states the same money as
«الاشتراك 120 جنيه في الشهر», but every gate read digits only: the candidate
was dropped, the price reader saw no currency, figures_of had no pair, and
monthly_amount was None. The word money reader turns a HARD-tier money figure
into the same (value, unit) pair the digit form makes, and the gates that
needed it now see it.

A price with no currency stays out: «الاشتراك مية وعشرين في الشهر» names no
money, so it is refused exactly as it was on 57b.
"""

import pytest

from app.brain import claim_ledger, sourcing


QUESTION = "الاشتراك في شاهد بكام في الشهر؟"
URLS = ("https://shahid.mbc.net/ar/subscribe", "https://www.mbc.net/ar/pricing")

ACCEPTED = (
    ("الاشتراك 120 جنيه في الشهر.", "الاشتراك 120 جنيه كل شهر."),
    ("الاشتراك مية وعشرين جنيه في الشهر.", "الاشتراك مية وعشرين جنيه كل شهر."),
)

REFUSED = (
    ("الاشتراك مية وعشرين في الشهر.", "الاشتراك مية وعشرين كل شهر."),
    ("الاشتراك مية وعشرين في الشهر كمان.", "الاشتراك مية وعشرين في الشهر كمان."),
    ("بيتكلف مية وعشرين في الشهر.", "بيتكلف مية وعشرين في الشهر."),
)


def _candidates(sentences):
    return [
        {"text": text, "url": url, "title": "شاهد"}
        for text, url in zip(sentences, URLS)
    ]


@pytest.mark.parametrize("sentences", ACCEPTED)
def test_a_price_in_words_is_accepted_like_the_digits(sentences):
    accepted = sourcing.sources_that_answer(QUESTION, _candidates(sentences))
    assert len(accepted) == 2, sentences
    assert len(sourcing.allowed_sources(QUESTION, accepted)) == 2
    assert sourcing.figure_allowed(QUESTION, accepted) is True


@pytest.mark.parametrize("sentences", REFUSED)
def test_a_price_with_no_currency_is_still_refused(sentences):
    accepted = sourcing.sources_that_answer(QUESTION, _candidates(sentences))
    assert accepted == [], sentences
    assert sourcing.figure_allowed(QUESTION, accepted) is False


def test_the_money_pair_matches_the_digit_shape():
    assert ("120", "جنيه") in sourcing.figures_of("الاشتراك مية وعشرين جنيه في الشهر.")
    assert ("120", "جنيه") in sourcing.figures_of("الاشتراك 120 جنيه في الشهر.")


def test_the_month_is_a_month():
    assert sourcing._period_named("الاشتراك مية وعشرين جنيه في الشهر.") == "month"
    assert sourcing.monthly_amount("الاشتراك مية وعشرين جنيه في الشهر.") == 120.0


def test_the_count_contract_still_holds():
    assert ("120", "قناه") in sourcing.figures_of("الباقة فيها مية وعشرين قناة.")
    assert sourcing.carries_the_number_type("count", "الباقة فيها مية وعشرين قناة.")


def test_a_soft_figure_adds_no_money_pair():
    assert sourcing.word_money_pairs("في تلات حاجات كده.") == set()


@pytest.mark.parametrize("question", ("عندي كام قناة؟", "عدد القنوات كام؟", "كام قناة فيه؟"))
def test_a_price_does_not_answer_a_count_question(question):
    assert claim_ledger._answers_the_question("الاشتراك مية وعشرين في الشهر.", question) is False
    assert claim_ledger._answers_the_question("الباقة فيها مية وعشرين قناة.", question) is True
