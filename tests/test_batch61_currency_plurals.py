"""A price written with the plural of its currency is still money.

«مية وعشرين جنيهات في الشهر» is how he writes 120 EGP a month. The money
readers only recognised the singular «جنيه», so the whole sentence fell out of
the money path and the plural was even counted as a thing.
"""

import pytest

from app.brain import sourcing


PLURAL_CASES = [
    "مية وعشرين جنيهات في الشهر",
]


@pytest.mark.parametrize("sentence", PLURAL_CASES)
def test_a_word_price_in_the_plural_is_money(sentence):
    assert sourcing.price_numbers(sentence) == {"120"}
    assert sourcing.currencies_of(sentence) == {"جنيه"}
    assert sourcing.is_money_sentence(sentence) is True
    assert sourcing.local_price(sentence) == "120"
    assert sourcing.monthly_amount(sentence) == 120.0


def test_a_digit_price_in_the_plural_is_money():
    sentence = "الاشتراك 120 جنيهات في الشهر"
    assert sourcing.price_numbers(sentence) == {"120"}
    assert sourcing.currencies_of(sentence) == {"جنيه"}
    assert sourcing.local_price(sentence) == "120"
    assert sourcing.monthly_amount(sentence) == 120.0


def test_a_plural_currency_is_not_a_counted_thing():
    """Money is not a count: the plural must not satisfy a count question."""
    sentence = "مية وعشرين جنيهات في الشهر"
    assert sourcing._carries_a_count(sentence) is False
    assert sourcing.carries_the_number_type("count", sentence) is False


def test_a_foreign_plural_is_still_foreign_money():
    sentence = "مية وعشرين دولارات في الشهر"
    assert sourcing.price_numbers(sentence) == {"120"}
    assert sourcing.currencies_of(sentence) == {"دولار"}
    assert sourcing.is_local_currency("eg", sentence) is False


def test_the_singular_reads_exactly_as_before():
    sentence = "مية وعشرين جنيه في الشهر"
    assert sourcing.price_numbers(sentence) == {"120"}
    assert sourcing.local_price(sentence) == "120"
    assert sourcing.monthly_amount(sentence) == 120.0


def test_a_duration_is_still_not_money():
    """The date layer keeps its own figure and never becomes a price."""
    sentence = "أنا في كيميت من عشرين سنة"
    assert sourcing.price_numbers(sentence) == set()
    assert sourcing.currencies_of(sentence) == set()
    assert sourcing.is_money_sentence(sentence) is False
    assert sourcing._carries_a_count(sentence) is False
    assert sourcing.figures_of(sentence) == frozenset({("20", "سنه")})
