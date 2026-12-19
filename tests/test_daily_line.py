"""السطر اليومي للمالك (§6): الأرقام اللي بيتكلم بيها، و«مش مقيس» بدل الصفر."""

from app.brain import answer_cache


def test_the_line_uses_the_numbers_it_is_given():
    line = answer_cache.daily_line({"total": 120, "cache": 54, "books": 23,
                                    "inside": 77, "out": 43, "train": 38, "open": 5})
    assert "120" in line and "77" in line and "54" in line and "23" in line
    assert "38" in line and "5" in line


def test_an_unknown_number_says_unmeasured_not_zero():
    line = answer_cache.daily_line({"total": 10, "cache": None, "books": None,
                                    "inside": None, "out": None, "train": None,
                                    "open": None})
    assert "مش مقيس" in line
