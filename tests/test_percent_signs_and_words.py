"""He writes the percent sign and the word, not only "%"."""

from app import arithmetic


def test_the_arabic_percent_sign_is_read():
    line = arithmetic.solve("احسبلى ١٧٪ من ٣٤٠٠")
    assert line is not None
    assert "578" in line


def test_the_word_for_percent_is_read():
    line = arithmetic.solve("١٠٠٠ جنيه ناقص ٢٥ فالميه كام")
    assert line is not None
    assert "750" in line


def test_the_long_word_form_is_read():
    line = arithmetic.solve("1000 ناقص 25 في المية كام")
    assert line is not None
    assert "750" in line


def test_a_place_name_containing_the_word_is_not_a_percentage():
    assert arithmetic.solve("انا في المية مش عارف") is None


def test_a_currency_word_between_the_number_and_the_operation_is_ignored():
    assert "750" in (arithmetic.solve("1000 جنيه ناقص 25% كام") or "")
    assert "730" in (arithmetic.solve("لو معايا 1000 جنيه وصرفت 27% فاضل كام؟") or "")
