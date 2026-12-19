"""نظافة الرد."""
from __future__ import annotations

from app.brain import reply_hygiene as h


def test_talking_about_being_an_ai_is_flagged():
    assert h.meta_leak("كمساعد ذكاء اصطناعي، لا أستطيع") is True
    assert h.meta_leak("الوصال مكروه") is False


def test_two_apologies_are_flagged_one_is_not():
    assert h.apology_spam("آسف على التأخير، وأعتذر مرة تانية") is True
    assert h.apology_spam("آسف، الجواب كذا") is False


def test_a_filler_opener_is_flagged():
    assert h.filler_opener("بالطبع! الجواب") is True
    assert h.filler_opener("الجواب: الوصال مكروه") is False


def test_emoji_density_is_flagged_only_when_heavy():
    assert h.emoji_density("😂😂😂😂 نص") is True
    assert h.emoji_density("خلاص ✅") is False


def test_heading_spam_is_flagged():
    assert h.heading_spam("## أ\n## ب\n## ج\n## د") is True
    assert h.heading_spam("## عنوان\nنص") is False


def test_a_long_single_block_is_flagged():
    assert h.wall_of_text(" ".join(["كلمة"] * 150)) is True
    assert h.wall_of_text(" ".join(["كلمة"] * 150) + "\nسطر") is False


def test_notes_collect_the_problems():
    kinds = [note["kind"] for note in h.notes("بالطبع! كمساعد ذكاء اصطناعي آسف وأعتذر")]
    assert "filler" in kinds and "meta" in kinds and "apology" in kinds
