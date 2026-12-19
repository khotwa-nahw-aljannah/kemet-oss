"""بحث داخل الكتاب: صفحة ومقتطف، وباللهجة كمان."""
from __future__ import annotations

import pytest

from kemet_ext import booksearch as bs

BOOK_TEXT = (
    "مقدمة الكتاب عن أهمية النحو في فهم القرآن.\f"
    "الجملة الاسمية تتكون من مبتدأ وخبر، والمبتدأ مرفوع دائمًا.\f"
    "الجملة الفعلية تبدأ بفعل، والفاعل مرفوع، والمفعول به منصوب."
)


def book():
    return bs.from_text(BOOK_TEXT, name="شرح النحو")


def test_pages_are_split_on_the_form_feed():
    assert book().page_count == 3


def test_a_search_returns_the_right_page():
    results = bs.search(book(), "المبتدأ مرفوع")
    assert results and results[0]["page"] == 2


def test_the_result_carries_a_snippet_and_a_citation():
    top = bs.search(book(), "المبتدأ مرفوع")[0]
    assert "مبتدأ" in top["snippet"]
    assert "ص 2" in top["cite"]


def test_a_colloquial_query_still_finds_the_page():
    results = bs.search(book(), "إيه الجملة اللي فيها فاعل")
    assert results and results[0]["page"] == 3


def test_a_missing_query_returns_nothing():
    assert bs.search(book(), "ززززز") == []


def test_an_empty_query_returns_nothing():
    assert bs.search(book(), "  ") == []


def test_locating_an_exact_phrase_gives_the_page():
    out = bs.locate(book(), "الفاعل مرفوع")
    assert out["found"] is True and out["page"] == 3


def test_an_absent_phrase_is_not_invented():
    out = bs.locate(book(), "عبارة مش موجودة")
    assert out["found"] is False


def test_the_answer_says_it_did_not_find_instead_of_guessing():
    assert "ملقتش" in bs.answer(book(), "ززز")


def test_the_answer_cites_the_page():
    text = bs.answer(book(), "المبتدأ مرفوع")
    assert "ص 2" in text


def test_a_missing_file_is_refused():
    with pytest.raises(bs.BookError):
        bs.load("/لا/يوجد/كتاب.txt")


def test_a_file_is_loaded_from_disk(tmp_path):
    path = tmp_path / "book.txt"
    path.write_text(BOOK_TEXT, encoding="utf-8")
    loaded = bs.load(str(path), name="نحو")
    assert loaded.page_count == 3


def test_the_limits_say_the_book_stays_local():
    assert "جهازك" in bs.limits()["device"]
