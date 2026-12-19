"""جولة ٣ — الحارس على مستوى الجملة: الفحص قبل العرض مش بعده."""
from __future__ import annotations

import pytest

from kemet_ext import entry, sentence_stream as ss


def test_a_clean_stream_is_shown_in_pieces_and_matches_at_the_end():
    seen: list[str] = []
    guard = ss.SentenceGuard(seen.append)
    for piece in ("الجملة الأولى واضحة. ", "والتانية كمان واضحة. ", "والتالتة تمام."):
        guard.feed(piece)
    final = guard.flush()
    assert seen and len(seen) >= 2          # عرض تدريجي، مش مرة واحدة
    assert final.strip() == ("الجملة الأولى واضحة. والتانية كمان واضحة. والتالتة تمام.")
    assert seen[-1] == final.strip()


def test_a_bad_sentence_is_stopped_before_it_is_shown():
    seen: list[str] = []
    guard = ss.SentenceGuard(seen.append)
    guard.feed("أهلاً بيك، إيه الأخبار؟ ")
    with pytest.raises(ss.Blocked):
        guard.feed("فاكر لما اتكلمنا قبل كده عن السفر؟ ")
    assert guard.blocked
    assert all("فاكر لما" not in text for text in seen)
    assert "فاكر لما" not in guard.shown


def test_a_late_sentence_after_a_block_is_not_shown():
    seen: list[str] = []
    guard = ss.SentenceGuard(seen.append)
    with pytest.raises(ss.Blocked):
        guard.feed("فاكر لما اتكلمنا قبل كده؟ ")
    guard.feed("وجملة تانية بعدها. ")       # بعد الوقف: مفيش عرض
    assert "وجملة تانية" not in guard.shown


def test_short_sentences_do_not_edit_on_every_sentence():
    seen: list[str] = []
    guard = ss.SentenceGuard(seen.append, min_chars=40)
    for _ in range(5):
        guard.feed("قصير. ")
    assert guard.emissions == 0            # لسه ماتعدّاش حد التعديل
    guard.flush()
    assert guard.emissions == 1


def test_a_failing_sink_does_not_break_the_stream():
    def broken(_text):
        raise RuntimeError("تليجرام واقع")

    guard = ss.SentenceGuard(broken)
    guard.feed("جملة عادية جدًا بتتقال. ")
    assert guard.flush()                    # النص كمل عادي


def test_no_display_means_no_guard():
    assert ss.guarded(None) is None
    assert ss.guarded(lambda _t: None) is not None


def test_a_very_long_answer_stops_being_edited():
    seen: list[str] = []
    guard = ss.SentenceGuard(seen.append, min_chars=1, max_chars=50)
    guard.feed("جملة طويلة شوية عن الحد. " * 6)
    assert all(len(text) <= 50 for text in seen)


# ---- الوصل في الرد نفسه
def test_the_streamed_answer_is_checked_before_it_reaches_the_person():
    shown: list[str] = []

    def stream(prompt, on_delta):
        for piece in ("أهلاً بيك. ", "فاكر لما اتكلمنا قبل كده؟ ", "باقي الكلام."):
            on_delta(piece)
        return "أهلاً بيك. فاكر لما اتكلمنا قبل كده؟ باقي الكلام."

    answer = entry.respond("عامل إيه؟", stream=stream, on_delta=shown.append)
    assert answer.text
    assert all("فاكر لما" not in text for text in shown)
    assert any("جملة اتمنعت" in note for note in answer.notes)


def test_a_clean_streamed_answer_keeps_its_text():
    shown: list[str] = []

    def stream(prompt, on_delta):
        for piece in ("الجواب بسيط. ", "ومفيش فيه أي ادعاء."):
            on_delta(piece)
        return "الجواب بسيط. ومفيش فيه أي ادعاء."

    answer = entry.respond("سؤال", stream=stream, on_delta=shown.append)
    assert shown and "الجواب بسيط" in answer.text
    assert any("تحديثات معروضة" in note for note in answer.notes)
