"""تطبيع اللهجة: البحث يلاقي الفصحى من كلام عامي."""
from __future__ import annotations

from kemet_ext import dialect


def test_a_colloquial_question_becomes_standard():
    assert "ما" in dialect.normalize("إيه معنى الفوتوسينثيسيس")


def test_how_and_why_are_mapped():
    assert dialect.normalize("إزاي أعمل ده") == "كيف أعمل هذا" or "كيف" in dialect.normalize("إزاي أعمل ده")
    assert "لماذا" in dialect.normalize("ليه بتحصل كده")


def test_negation_is_mapped():
    assert "ليس" in dialect.normalize("مش فاهم")


def test_particles_are_dropped():
    assert dialect.normalize("طب يا أحمد") == "أحمد"


def test_search_terms_drop_punctuation_and_duplicates():
    terms = dialect.search_terms("إيه معنى الطاقة؟ الطاقة إيه")
    assert "؟" not in " ".join(terms)
    assert terms.count("الطاقة") == 1


def test_improved_reports_whether_anything_changed():
    assert dialect.improved("إيه ده") is True
    assert dialect.improved("ما هذا") is False


def test_normalising_twice_is_stable():
    once = dialect.normalize("عايز أعرف إيه معنى ده")
    assert dialect.normalize(once) == once
