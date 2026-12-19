"""درجة اليقين: النبرة بتتغير مع الدليل."""
from __future__ import annotations

from kemet_ext import azhari, claim_guard, honesty


def test_a_sourced_claim_is_stated_as_fact():
    out = claim_guard.certainty(source="bank",
                                results=[honesty.Result("bank", True)])
    assert out["level"] == "verified"


def test_an_unsourced_but_possible_claim_is_hedged():
    out = claim_guard.certainty(has_source_text=True)
    assert out["level"] == "likely"


def test_an_unresolved_claim_says_so():
    out = claim_guard.certainty()
    assert out["level"] == "unresolved"
    assert "مش بخمّن" in out["tone"]


def test_phrasing_follows_the_level():
    assert claim_guard.phrase("verified", "النص") == "النص"
    assert claim_guard.phrase("likely", "النص").startswith("غالبًا")
    assert claim_guard.phrase("unresolved", "النص").startswith("مش محسوم")


def test_out_of_scope_is_detected_between_subjects():
    out = azhari.out_of_scope("إيه حكم الزكاة في المال", subject="النحو")
    assert out["out"] is True
    assert out["subject"] == "الفقه"


def test_in_scope_questions_pass():
    assert azhari.out_of_scope("إعراب المبتدأ", subject="النحو")["out"] is False
