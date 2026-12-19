"""التواريخ العربية: بكرة، بعد بكرة، الجمعة الجاية، آخر الشهر."""
from __future__ import annotations

from datetime import datetime, timedelta

from kemet_ext import dates_ar as da

NOW = datetime(2026, 12, 13, 15, 0)   # الأحد


def test_tomorrow_is_tomorrow_at_nine():
    out = da.parse_relative("فكرني بكرة", NOW)
    assert out["when"].date() == (NOW + timedelta(days=1)).date()
    assert out["when"].hour == 9


def test_the_day_after_tomorrow():
    assert da.parse_relative("بعد بكرة", NOW)["when"].day == 15


def test_today_is_today():
    assert da.parse_relative("النهاردة", NOW)["when"].day == 13


def test_in_two_weeks():
    assert da.parse_relative("بعد أسبوعين", NOW)["when"].day == 27


def test_in_three_days_with_arabic_digits():
    assert da.parse_relative("بعد ٣ أيام", NOW)["when"].day == 16


def test_next_friday_is_the_coming_friday():
    when = da.parse_relative("الجمعة الجاية", NOW)["when"]
    assert when.weekday() == 4
    assert when > NOW


def test_a_weekday_name_resolves_to_that_weekday():
    when = da.parse_relative("السبت", NOW)["when"]
    assert when.weekday() == 5


def test_the_end_of_the_month():
    when = da.parse_relative("آخر الشهر", NOW)["when"]
    assert when.day == 31


def test_an_unknown_date_returns_none_and_asks():
    out = da.parse_relative("في وقت ما", NOW)
    assert out["when"] is None
    assert "مش قادر" in out["why"]


def test_weekday_of_names_the_day():
    assert da.weekday_of(NOW) == "الأحد"
