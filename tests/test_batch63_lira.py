"""The lira is money like the other currencies.

The price-noun list in the number words has held «ليره» for a while, so a lira
figure was already read as a price, but the currency readers never knew the
word: the money path dropped it and the sentence came back with no price at
all. Half-known is the worse state, so the lira joins the one currency
dictionary with every other currency, and its forms come with it.
"""

import pytest

from app.brain import number_words, sourcing


LIRA_FORMS = ["ليره", "ليرات", "ليرتين", "ليرتان"]


def test_the_lira_is_in_the_one_currency_dictionary():
    assert "ليره" in sourcing._CURRENCY_UNITS
    assert sourcing.is_currency("ليره") is True
    for form in LIRA_FORMS:
        assert sourcing._currency_singular(form) == "ليره", form


@pytest.mark.parametrize("form", LIRA_FORMS)
def test_a_lira_price_in_words_is_money(form):
    for sentence in (f"مية وعشرين {form} في الشهر", f"مية وعشرين {form}"):
        figures = number_words.figures(sentence)
        assert [(f.tier, f.reason) for f in figures] == [
            (number_words.HARD, "price")
        ], (form, sentence)
        assert sourcing.price_numbers(sentence) == {"120"}, (form, sentence)
        assert sourcing.currencies_of(sentence) == {"ليره"}, (form, sentence)
        assert sourcing.is_money_sentence(sentence) is True, (form, sentence)


@pytest.mark.parametrize("form", LIRA_FORMS)
def test_a_lira_price_in_digits_is_money(form):
    sentence = f"الاشتراك 120 {form} في الشهر"
    assert sourcing.price_numbers(sentence) == {"120"}, (form, sentence)
    assert sourcing.currencies_of(sentence) == {"ليره"}, (form, sentence)


def test_a_lira_is_not_the_local_currency():
    assert sourcing.is_local_currency("eg", "مية وعشرين ليره في الشهر") is False
    assert sourcing.local_price("مية وعشرين ليره في الشهر") == ""


def test_the_pound_is_still_the_local_currency():
    assert sourcing.is_local_currency("eg", "مية وعشرين جنيه في الشهر") is True
    assert sourcing.local_price("مية وعشرين جنيه في الشهر") == "120"
