"""A simple calculation is computed, not guessed by the model."""

from app import arithmetic


def test_a_percentage_off_is_computed():
    assert arithmetic.solve("2500 ناقص 37% كام؟") == "2,500 ناقص 37٪ = 1,575."


def test_a_percentage_on_is_computed():
    assert arithmetic.solve("100 زايد 20%") == "100 زايد 20٪ = 120."


def test_multiplication_and_division():
    assert arithmetic.solve("12 في 5") == "12 × 5 = 60."
    assert arithmetic.solve("100 مقسوم على 4") == "100 ÷ 4 = 25."


def test_a_price_question_is_not_arithmetic():
    assert arithmetic.solve("سعر لابتوب Lenovo IdeaPad Slim 3 في مصر") is None
