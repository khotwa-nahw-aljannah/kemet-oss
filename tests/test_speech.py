"""الصوت: تقطيع الكلام، تقدير الزمن، ومفيش ادعاء بملف صوتي مش موجود."""
from __future__ import annotations

from kemet_ext import speech


def test_sentences_split_on_arabic_punctuation():
    parts = speech.split_sentences("إزاي حالك؟ تمام. الحمد لله")
    assert parts == ["إزاي حالك؟", "تمام.", "الحمد لله"]


def test_chunks_never_split_a_word():
    text = "كلمة " * 60
    for piece in speech.chunks(text, max_chars=40):
        assert len(piece) <= 40
        assert not piece.startswith(" ")
        assert "  " not in piece


def test_a_long_sentence_is_broken_without_losing_words():
    text = " ".join(f"كلمة{i}" for i in range(50))
    pieces = speech.chunks(text, max_chars=60)
    assert len(pieces) > 1
    assert " ".join(pieces).split() == text.split()


def test_plan_has_a_pause_between_segments_only():
    plan = speech.plan("جملة أولى. جملة تانية.")
    assert len(plan.segments) == 2
    assert plan.segments[0].pause_ms > 0
    assert plan.segments[-1].pause_ms == 0


def test_estimated_seconds_grows_with_length():
    short = speech.plan("أهلا").est_seconds
    long = speech.plan("أهلا " * 40).est_seconds
    assert long > short


def test_the_profile_is_egyptian_by_default():
    assert speech.DEFAULT_PROFILE.lang == "ar-EG"


def test_a_faster_rate_shortens_the_estimate():
    text = "جملة " * 30
    normal = speech.plan(text).est_seconds
    fast = speech.plan(text, speech.VoiceProfile(rate=1.5)).est_seconds
    assert fast < normal


def test_an_empty_text_gives_an_empty_plan():
    plan = speech.plan("")
    assert plan.segments == [] and plan.est_seconds == 0.0


def test_stt_request_admits_it_needs_a_provider():
    request = speech.stt_request("audio/mpeg")
    assert request["needs_provider"] is True
    assert request["audio_mime"] == "audio/mpeg"
    assert request["language"] == "ar"


def test_no_audio_is_never_claimed():
    assert speech.never_claim_audio(True) == ""
    assert "مقدرتش" in speech.never_claim_audio(False)
