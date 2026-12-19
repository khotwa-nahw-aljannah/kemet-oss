"""المطابقة على مستوى الباب (قرار الوالد، ١٩ ديسمبر ٢٠٢٦)."""

import json
import pathlib

from app.brain import rag_chat


def _book(name: str) -> list[dict]:
    path = pathlib.Path("data/classical") / name
    return json.loads(path.read_text(encoding="utf-8"))


def test_the_chapter_title_is_kept_with_the_page():
    rows = _book("fiqh-kafi.json")
    titles = {row["heading"] for row in rows}
    assert any("باب" in title for title in titles)


def test_a_question_about_breaking_the_fast_quotes_from_that_chapter():
    rows = _book("fiqh-kafi.json")
    pages = [row for row in rows if "يفسد الصوم" in row["heading"]][:3]
    assert pages
    quote = rag_chat.book_quote_answer(
        "ما هي مفسدات الصوم؟", [{**page, "rank": 2.0} for page in pages])
    assert quote, "الباب موجود والاقتباس لازم يطلع"
    assert "ص" in quote


def test_the_quote_is_not_from_another_topic():
    # صفحة عن أحكام الميت في سؤال عن الفاتحة: ممنوعة.
    rows = _book("fiqh-mubdic.json")
    dead = [row for row in rows if "غسله" in row["body"]][:1]
    if not dead:
        return
    quote = rag_chat.book_quote_answer(
        "ما حكم قراءة الفاتحة في الصلاة؟", [{**dead[0], "rank": 2.0}])
    assert quote == ""
