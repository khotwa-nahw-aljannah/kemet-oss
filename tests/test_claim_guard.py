"""حارس الادعاءات: الافتراضي رفض، والأرقام الهندية بتتطبع."""
from __future__ import annotations

from kemet_ext import claim_guard as cg
from kemet_ext import honesty


def test_arabic_indic_digits_are_normalised():
    assert cg.normalize_digits("السعر ٥٠ جنيه") == "السعر 50 جنيه"
    assert cg.normalize_digits("۱۲۳") == "123"


def test_numbers_are_extracted_after_normalising():
    assert cg.extract_numbers("من ٥٠ إلى ٧٥") == ["50", "75"]


def test_a_claim_with_a_number_and_no_source_is_questioned():
    out = cg.verdict("سعر الكتاب ٥٠ جنيه")
    assert out["verdict"] == "ask"


def test_the_same_claim_with_a_source_is_accepted():
    bank = honesty.Result("bank", True)
    out = cg.verdict("سعر الكتاب 50 جنيه", source="bank", results=[bank])
    assert out["verdict"] == "accept"


def test_a_declarative_without_a_number_is_dropped():
    assert cg.verdict("ده أفضل كتاب في المنهج")["verdict"] == "silent"


def test_a_question_is_not_a_claim():
    assert cg.verdict("إيه سعر الكتاب؟")["verdict"] == "accept"


def test_an_unknown_source_label_is_not_a_source():
    assert cg.verdict("سعر الكتاب 50", source="حد قال لي")["verdict"] == "ask"


def test_filtering_keeps_only_sourced_sentences():
    sentences = ["سعر الكتاب 50 جنيه", "إيه رأيك؟"]
    assert cg.filter_sentences(sentences) == ["إيه رأيك؟"]


# px3-14 — المصدر لازم نتيجة أداة حقيقية
def test_a_bare_source_word_is_not_a_source():
    assert cg.has_source("سعر الكتاب 50", source="tool") is False
    assert cg.has_source("سعر الكتاب 50", source="tool",
                         results=[honesty.Result("tool", True)]) is True
    assert cg.has_source("سعر الكتاب 50", source="tool",
                         results=[honesty.Result("tool", False)]) is False


def test_a_result_object_carries_its_own_truth():
    assert cg.has_source("", source=honesty.Result("bank", True)) is True
    assert cg.has_source("", source=honesty.Result("bank", False)) is False


def test_a_made_up_source_name_is_refused():
    assert cg.has_source("", source="حد قال لي") is False
