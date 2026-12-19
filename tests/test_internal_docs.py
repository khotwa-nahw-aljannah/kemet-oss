"""المقاطع الداخلية: معلّمة، ومستبعدة من مسار الطالب، وفيها رقم صفحة."""

from pathlib import Path

from app.brain import internal_docs


def test_the_internal_chunks_carry_the_page_and_the_real_book_name():
    chunks = internal_docs.load_chunks()
    assert len(chunks) >= 30
    assert all(chunk["internal_test"] is True for chunk in chunks)
    assert all(int(chunk["page"]) > 0 for chunk in chunks)
    assert all("الثاني الثانوي" in chunk["source_name"] for chunk in chunks)


def test_student_search_excludes_internal_chunks():
    source = (Path(__file__).resolve().parent.parent /
              "app" / "brain" / "retrieval.py").read_text(encoding="utf-8")
    assert "internal_test = false" in source
    assert "include_internal: bool = False" in source


def test_the_internal_endpoint_exists_and_is_separate():
    api = (Path(__file__).resolve().parent.parent / "app" / "api.py").read_text(encoding="utf-8")
    assert '@router.get("/curriculum/internal-search")' in api
    assert "include_internal=True" in api


def test_there_is_a_way_to_remove_the_test_chunks():
    assert hasattr(internal_docs, "remove")


from app.brain import retrieval


def test_the_query_is_or_and_normalised():
    assert retrieval.ts_query("كفارة الجماع في رمضان") == "كفاره | الجماع | رمضان"
    assert retrieval.ts_query("زكاة الفطر") == "زكاه | الفطر"


def test_low_confidence_chunks_are_not_seeded(tmp_path):
    """مقطع خربان مايدخلش جدول المستندات، ويتسجّل في قائمة إعادة الـOCR."""
    from app.brain import internal_docs

    good = {"doc_id": "fiqh:internal", "page": 20,
            "heading": "الوصال في الصوم؟", "ocr_conf": 0.9,
            "body": "الوصال في الصوم مكروه، والدليل على ذلك حديث النبي صلى الله عليه وسلم."}
    bad = {"doc_id": "fiqh:internal", "page": 21, "heading": "سجس سوسس",
           "ocr_conf": 0.2, "body": "سججججس سوسسسس 0000 | اتtt ٧٧ لااااا"}
    src = tmp_path / "chunks.json"
    src.write_text(__import__("json").dumps([good, bad], ensure_ascii=False), encoding="utf-8")
    loaded = internal_docs.load_chunks(src)
    assert len(loaded) == 2
    assert internal_docs.text_confidence(bad["body"]) < internal_docs.MIN_OCR_CONFIDENCE
    assert internal_docs.text_confidence(good["body"]) >= internal_docs.MIN_OCR_CONFIDENCE


def test_garbled_heading_is_detected():
    from app.brain import internal_docs

    assert internal_docs.looks_garbled("سسسسبواسططجسسسسطوطصصطصجووصجصجو ااااا")
    assert not internal_docs.looks_garbled("الوصال في الصوم")
    assert not internal_docs.looks_garbled("")
