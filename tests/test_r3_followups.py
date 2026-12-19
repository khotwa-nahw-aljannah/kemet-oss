"""بقية جولة ٣: النطاق المحجوب، الملف المفقود، وحدود الكلمات."""
from __future__ import annotations

import pytest

from kemet_ext import browser_agent as ba
from kemet_ext import context_budget as cb
from kemet_ext import memory_write, transcribe as tr


def _public(*_a, **_k):
    return [(2, 1, 6, "", ("93.184.216.34", 0))]


# own-6 — الحجب على اسم النطاق مش نص جوه الرابط
def test_a_blocked_domain_blocks_its_subdomains():
    policy = ba.Policy(blocked_domains=("bank.example",))
    assert ba.blocked_domain("https://app.bank.example/login", policy) == "bank.example"
    assert ba.blocked_domain("https://bank.example/login", policy) == "bank.example"


def test_a_lookalike_domain_is_not_blocked():
    policy = ba.Policy(blocked_domains=("bank.example",))
    assert ba.blocked_domain("https://notbank.example.evil/", policy) == ""
    assert ba.blocked_domain("https://bank.example.evil/", policy) == ""
    assert ba.domain_allowed("https://bank.example.evil/", policy,
                             resolver=_public) is True


def test_the_blocked_name_is_not_matched_inside_the_path():
    policy = ba.Policy(blocked_domains=("bank.example",))
    assert ba.domain_allowed("https://news.example/bank.example", policy,
                             resolver=_public) is True


# own-5 — ملف مش موجود
def test_a_missing_audio_file_is_refused():
    decision = tr.decide(tr.AudioJob("/tmp/مفيش-ملف-بالاسم-ده.ogg", 12), local=True)
    assert decision.allowed is False and "مش موجود" in decision.reason


def test_an_empty_file_is_refused(tmp_path):
    path = tmp_path / "empty.ogg"
    path.write_bytes(b"")
    decision = tr.decide(tr.AudioJob(str(path), 12), local=True)
    assert decision.allowed is False and "فاضي" in decision.reason


# px3-7 — القص على حدود الكلمات
def test_the_turn_is_cut_between_words_not_inside_one():
    builder = cb.ContextBuilder(ceiling=40)
    builder.add("guidance", "متكذبش")
    turn = "كلمة طويلة جدا " * 40
    built = builder.build(current_turn=turn)
    assert built["truncated"] is True
    words = set(built["text"].split())
    assert words <= {"متكذبش", "كلمة", "طويلة", "جدا"}      # كل كلمة كاملة


# px3-16 — FACT_CLAIM بحدود كلمة
def test_a_word_that_merely_contains_a_fact_word_is_not_a_fact():
    assert memory_write.make_note("احفظلي عدة كتب").kind == "user_note"
    assert memory_write.make_note("احفظلي سعر الكتاب").kind == "fact"
