"""Every form of a currency is money: the singular, the dual and the plural.

He writes «مية وعشرين جنيهين» as often as «مية وعشرين جنيه». The number-word
tiering knew a hand list of currency words, so a currency form that was not on
it made the figure soft, and a soft figure never becomes money.

The rule here is the class, not the list: every form the currency dictionary
holds is a price noun after a spoken number, and the money readers accept the
same forms the digit readers do.
"""

import pytest

from app.brain import number_words, sourcing


# Every form the dictionary knows, singulars included, so a currency added
# later is covered without touching this file.
CURRENCY_FORMS = sorted(
    set(sourcing._CURRENCY_SINGULARS) | set(sourcing._CURRENCY_SINGULARS.values())
)


@pytest.mark.parametrize("form", CURRENCY_FORMS)
def test_a_currency_form_after_a_spoken_number_is_a_price(form):
    for sentence in (f"مية وعشرين {form} في الشهر", f"مية وعشرين {form}"):
        figures = number_words.figures(sentence)
        assert [(f.tier, f.reason) for f in figures] == [
            (number_words.HARD, "price")
        ], (form, sentence)
        assert sourcing.price_numbers(sentence) == {"120"}, (form, sentence)


@pytest.mark.parametrize("form", CURRENCY_FORMS)
def test_the_money_readers_accept_every_currency_form(form):
    sentence = f"مية وعشرين {form} في الشهر"
    canonical = sourcing._currency_singular(form)
    assert sourcing.currencies_of(sentence) == {canonical}, (form, sentence)
    assert sourcing.is_money_sentence(sentence) is True, (form, sentence)


@pytest.mark.parametrize("form", CURRENCY_FORMS)
def test_a_digit_price_in_any_currency_form_is_money(form):
    sentence = f"الاشتراك 120 {form} في الشهر"
    assert sourcing.price_numbers(sentence) == {"120"}, (form, sentence)
    assert sourcing.currencies_of(sentence) == {
        sourcing._currency_singular(form)
    }, (form, sentence)


def test_the_local_currency_is_still_recognised_in_the_plural():
    assert sourcing.is_local_currency("eg", "مية وعشرين جنيهات في الشهر") is True
    assert sourcing.is_local_currency("eg", "مية وعشرين جنيهين في الشهر") is True
    assert sourcing.local_price("مية وعشرين جنيهين في الشهر") == "120"
    assert sourcing.monthly_amount("مية وعشرين جنيهين في الشهر") == 120.0


def test_a_foreign_currency_in_the_dual_is_still_foreign():
    assert sourcing.is_local_currency("eg", "مية وعشرين دولارين في الشهر") is False


def test_a_counted_thing_is_still_a_count():
    """The price rule must not turn a counted noun into money."""
    sentence = "مية وعشرين قناة في الشهر"
    figures = number_words.figures(sentence)
    # A channel count is a feature of the offer, not a price, and it stays one.
    assert [f.reason for f in figures] == ["offer"]
    assert sourcing.price_numbers(sentence) == set()
    assert sourcing.currencies_of(sentence) == set()
    assert sourcing._carries_a_count(sentence) is True


def test_a_duration_is_still_not_money():
    sentence = "أنا في كيميت من عشرين سنة"
    assert sourcing.price_numbers(sentence) == set()
    assert sourcing.is_money_sentence(sentence) is False
    assert number_words.figures(sentence)[0].reason == "date"
