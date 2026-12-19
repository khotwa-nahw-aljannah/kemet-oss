"""ربط الادعاء بالدليل النصي: نص مقروء ≠ استنتاج."""

from app.brain.claim_ledger import (
    INFERENCE_BASIS,
    TEXT_BASIS,
    Claim,
    LedgerEntry,
    SupportSpan,
)


CLAIM = Claim(sentence="الماء بيغلي عند مية درجة.", claim_type="figure",
              figure="100", subject_key="ماء")


def test_a_claim_with_a_read_span_is_backed_by_text():
    entry = LedgerEntry(claim=CLAIM, spans=(SupportSpan(
        sentence="الماء بيغلي عند مية درجة.", kind="web",
        url="https://example.com/water", domain="example.com"),))

    assert entry.basis == TEXT_BASIS
    assert entry.basis_line() == "الأساس: نص مقروء من example.com."


def test_a_claim_without_spans_is_an_inference():
    entry = LedgerEntry(claim=CLAIM)

    assert entry.basis == INFERENCE_BASIS
    assert "استنتاج" in entry.basis_line()


def test_a_span_without_a_domain_still_names_a_source():
    entry = LedgerEntry(claim=CLAIM, spans=(SupportSpan(sentence="نص"),))

    assert entry.basis_line() == "الأساس: نص مقروء من مصدر."


def test_the_old_sourced_flag_is_unchanged():
    assert LedgerEntry(claim=CLAIM).sourced is False
    assert LedgerEntry(claim=CLAIM, spans=(SupportSpan(sentence="نص"),)).sourced is True
