"""الكتب الكلاسيكية في الذاكرة: بتتحمّل من الملفات، وبتلاقي الباب الصح، ومفيش قاعدة.

القاعدة اللي اتكسرت ١٩ ديسمبر ٢٠٢٦: تحميل الكتب في Postgres مالّى الـvolume
(٤٣٤ ميجا) فوقّع الخدمة. الفحص هنا بيتأكد إن المصدر بقى الملفات.
"""
from __future__ import annotations

import pytest

from app.brain import classical_memory


def test_loads_the_two_books_from_the_repo():
    # ٢١٣٦ صفحة المُقنع + ١٤٦٦ صفحة الكافي.
    assert classical_memory.page_count() == 3602


def test_finds_the_chapter_about_prayer_in_congregation():
    hits = classical_memory.search("ما حكم صلاة الجماعة في الإسلام؟", 3)
    assert hits, "لازم يلاقي باب صلاة الجماعة"
    headings = " ".join(hit["heading"] for hit in hits)
    assert "صلاة الجماعة" in headings


def test_finds_the_chapter_about_what_breaks_the_fast():
    hits = classical_memory.search("ما هي مفسدات الصوم؟", 5)
    headings = " ".join(hit["heading"] for hit in hits)
    assert "يفسد الصوم" in headings or "الصيام" in headings


def test_hits_look_like_retrieval_hits_so_the_rest_of_the_path_accepts_them():
    hit = classical_memory.search("ما حكم صلاة الجماعة؟", 1)[0]
    for key in ("doc_id", "page", "heading", "body", "rank", "source_name"):
        assert key in hit
    assert hit["doc_id"].startswith("book-text:")
    assert 0 < float(hit["rank"]) <= 1


def test_empty_question_returns_nothing():
    assert classical_memory.search("", 3) == []
    assert classical_memory.search("في من على", 3) == []
