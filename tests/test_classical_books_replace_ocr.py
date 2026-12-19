"""نص كلاسيكي نضيف بدل OCR مبعتر (١٩ ديسمبر ٢٠٢٦)."""

import json
import pathlib

from app.brain import classical_books


def test_the_converter_output_is_shaped_for_the_documents_table():
    path = pathlib.Path("data/classical/fiqh-mubdic.json")
    assert path.exists(), "الكتاب الكلاسيكي لازم يبقى في الشجرة"
    rows = json.loads(path.read_text(encoding="utf-8"))
    assert len(rows) > 1000
    first = rows[0]
    assert set(("doc_id", "page", "heading", "body", "source_name")) <= set(first)
    assert first["doc_id"].startswith("book-text:mubdic_")
    assert isinstance(first["page"], int)


def test_the_text_reads_like_sentences_not_ocr_noise():
    rows = json.loads(
        pathlib.Path("data/classical/fiqh-mubdic.json").read_text(encoding="utf-8"))
    body = rows[0]["body"]
    words = body.split()
    # نص OCR المبعتر فيه توكنز حرف واحد كتير وحروف لاتينية داخلة الكلام.
    one_letter = sum(1 for w in words if len(w) == 1)
    assert one_letter / max(1, len(words)) < 0.25
    assert not any(ch.isascii() and ch.isalpha() for ch in body)


def test_seeding_is_versioned_so_it_does_not_run_every_boot():
    source = pathlib.Path("app/brain/classical_books.py").read_text(encoding="utf-8")
    assert "kemet_seed_versions" in source
    assert "_stored_version" in source


def test_the_boot_path_seeds_the_classical_books():
    source = pathlib.Path("app/main.py").read_text(encoding="utf-8")
    assert "classical_books.seed" in source
