"""جدول المنهج من فهرس البنوك + تصنيف الأدوات على المواد."""

import pytest

from app.brain import curriculum, tool_subjects


def test_the_index_has_the_expected_coverage():
    counts = curriculum.counts()
    # الفهرس فيه ٢٧ مادة، واحدة منهم بلا بنوك — التغطية الفعلية ٢٦.
    assert counts["subjects"] == 26
    assert counts["branches"] == 119
    assert counts["banks"] == 1697
    assert counts["questions"] == 32923


def test_the_empty_subject_is_reported_not_hidden():
    import json

    raw = json.loads(curriculum.index_path().read_text(encoding="utf-8"))
    with_banks = [s for s in raw["subjects"] if any(b.get("banks") for b in s.get("branches") or [])]
    assert len(raw["subjects"]) == 27
    assert len(with_banks) == 26


def test_duplicate_banks_are_not_curriculum():
    rows = curriculum.load_rows()
    assert all(row["bank_key"].startswith("qz:bank:") for row in rows)
    assert len({row["bank_key"] for row in rows}) == len(rows)


def test_a_real_question_matches_its_bank():
    rows = curriculum.load_rows()
    target = rows[0]
    question = " ".join(target["keywords"][:4])
    hit = curriculum.match(question, rows)
    assert hit is not None
    assert hit["subject_id"] == target["subject_id"]
    assert hit["hits"] >= 2


def test_unrelated_text_does_not_match_anything():
    assert curriculum.match("عايز أطبخ مكرونة بالبشاميل النهاردة", curriculum.load_rows()) is None


def test_every_tool_is_either_classified_or_explicitly_unclassified():
    registry = tool_subjects.registry()
    assert registry["approximate"] is True
    assert registry["total"] == registry["classified"] + registry["unclassified"]
    assert registry["unclassified"] > 0
    known = tool_subjects.subject_ids()
    assert {item["subject_id"] for item in registry["subjects"]} <= known


def test_the_guard_uses_the_curriculum_table_when_the_question_bank_is_missing(monkeypatch):
    """على السيرفر بنك الأسئلة مش موجود — الجدول لازم يشتغل بدله."""
    from app import banks
    from app.brain import curriculum_guard

    class EmptyIndex:
        passages: list = []

    monkeypatch.setattr(banks, "index", lambda: EmptyIndex())
    curriculum_guard._chapters.cache_clear()
    try:
        chapters = curriculum_guard._chapters()
        assert len(chapters) == 1697
        decision = curriculum_guard.classify("الفقري الفقرات الجمجمة")
        assert decision["chapter"]
        assert decision["verdict"] != "outside"
    finally:
        curriculum_guard._chapters.cache_clear()


def test_document_chunks_come_from_the_curriculum_index():
    """مقاطع البحث بتتبني من فهرس المنهج — ١٧٩ بنك لمادة الرياضيات."""
    rows = curriculum.document_rows(("math",))
    assert len(rows) == 179
    assert all(row["body"].strip() for row in rows)
    assert all(row["doc_id"] == "curriculum:math" for row in rows)
    assert any("رياضيات" in row["heading"] for row in rows)


def test_every_indexed_subject_is_loaded():
    """كل مواد الفهرس محمّلة — مش math بس (١٦ ديسمبر ٢٠٢٦).

    قبل كده كان `("math",)`: سؤال أدب/عربي/أحياء مالقاش مقطع، فالنموذج جاوب
    من دماغه بلا مصدر. دلوقتي أي مادة في الفهرس ليها مقاطع في kemet_documents.
    """
    assert "math" in curriculum.SEEDED_SUBJECTS
    assert "chem" in curriculum.SEEDED_SUBJECTS
    assert "bio" in curriculum.SEEDED_SUBJECTS
    assert len(curriculum.SEEDED_SUBJECTS) > 1
    headings = " ".join(row["heading"] for row in curriculum.document_rows())
    assert "كيمياء" in headings
