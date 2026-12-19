"""A number word-multiplied by a number is arithmetic, not a search."""

from app import web_search


def test_the_word_for_times_between_numbers_is_arithmetic():
    assert web_search.is_arithmetic("عايز اعرف 150 في 45 كام") is True


def test_the_same_word_without_numbers_is_not_arithmetic():
    assert web_search.is_arithmetic("عايز اعرف ايه اللي في مصر") is False
