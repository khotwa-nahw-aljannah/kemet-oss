"""بوابة الخصوصية على مسار الفويس الحقيقي (d14-1 وd14-3).

القاعدتين تحت الاختبار: القاعدة الصوتية بتشتغل من غير توصيل يدوي (بتقيس
المدة من الملف نفسه)، والمسار الحقيقي مايبعتش صوت شخصي لمزوّد خارجي من غير
موافقة صريحة.
"""

from __future__ import annotations

import os
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from kemet_ext import transcribe as rules


def _ogg(seconds: float) -> bytes:
    """أقل ملف Ogg صالح: صفحة واحدة بجرانول بيقول المدة."""
    granule = int(seconds * 48000)
    # Ogg page: capture(4) + version(1) + header_type(1) + granule(8)
    header = b"OggS" + b"\x00\x02" + struct.pack("<q", granule)
    return header + b"\x00" * 64


def _job(tmp_path, seconds: float, **kwargs) -> rules.AudioJob:
    path = tmp_path / "note.ogg"
    path.write_bytes(_ogg(seconds))
    return rules.AudioJob(path=str(path), seconds=0.0, **kwargs)


def test_d14_3_the_rule_measures_the_file_itself(tmp_path):
    """d14-3: قبل الإصلاح كل ملف كان بيترفض لأن المدة مش مقاسة."""
    job = _job(tmp_path, 12.0)

    assert rules.measured_seconds(job) > 11
    decision = rules.decide(job, local=False)
    assert "مقاسة" not in decision.reason


def test_d14_3_a_personal_note_without_consent_is_refused(tmp_path):
    decision = rules.decide(_job(tmp_path, 5.0), local=False)

    assert decision.allowed is False
    assert decision.where == "refuse"


# بند المراجعة px-3-5 — الدليل على إنه مقفول
def test_d14_1_the_real_path_refuses_before_any_provider_call(monkeypatch):
    """d14-1: المسار بيرفض قبل الإرسال، مش بعد ما يبعت."""
    from app import transcribe as app_transcribe

    monkeypatch.delenv("KEMET_VOICE_REMOTE_CONSENT", raising=False)

    verdict = app_transcribe._privacy_verdict(_ogg(4.0), "audio/ogg")
    assert verdict.allowed is False
    assert verdict.where == "refuse"


def test_d14_1_consent_alone_does_not_open_personal_audio(monkeypatch):
    """القاعدة زي ما هي: الصوت الشخصي مابيطلعش للسحابة، ولو فيه موافقة.

    اللي بيفتحه محرك محلي بس. أي تغيير في السياسة دي قرار صاحب الصوت.
    """
    from app import transcribe as app_transcribe

    monkeypatch.setenv("KEMET_VOICE_REMOTE_CONSENT", "1")
    verdict = app_transcribe._privacy_verdict(_ogg(4.0), "audio/ogg")

    assert verdict.allowed is False
    assert "كلام شخصي" in verdict.reason


def test_d14_1_the_temporary_file_is_removed(monkeypatch, tmp_path):
    from app import transcribe as app_transcribe

    monkeypatch.setenv("KEMET_VOICE_REMOTE_CONSENT", "1")
    before = set(os.listdir("/tmp"))
    app_transcribe._privacy_verdict(_ogg(2.0), "audio/ogg")
    after = set(os.listdir("/tmp"))

    leftovers = [name for name in after - before if name.startswith("tmp")]
    assert leftovers == []


def test_d14_1_audio_that_is_not_ogg_is_refused(tmp_path):
    """ملف مش مقيس = مرفوض، مش معدي بالتخمين."""
    path = tmp_path / "note.bin"
    path.write_bytes(b"\x00" * 128)
    job = rules.AudioJob(path=str(path), seconds=0.0)

    decision = rules.decide(job, local=False)
    assert decision.allowed is False
    assert "مقاسة" in decision.reason


def test_d14_2_the_transcript_is_not_stored_by_default(monkeypatch):
    """d14-2: نص الفويس مابيتخزنش خام. الحالة بس هي اللي بتتسجل."""
    from app import transcribe as app_transcribe

    monkeypatch.delenv("KEMET_TRANSCRIPT_KEEP", raising=False)
    assert app_transcribe._keep_transcripts() is False


def test_d14_2_keeping_the_text_is_an_explicit_choice(monkeypatch):
    from app import transcribe as app_transcribe

    monkeypatch.setenv("KEMET_TRANSCRIPT_KEEP", "1")
    assert app_transcribe._keep_transcripts() is True


def test_the_local_engine_is_detected_from_the_environment(monkeypatch, tmp_path):
    """محرك whisper.cpp محلي: تنفيذي + موديل، والاتنين بيتفحصوا فعلاً."""
    from app import local_stt

    binary = tmp_path / "whisper-cli"
    binary.write_text("#!/bin/sh\necho 'نص من المحرك المحلي'\n")
    binary.chmod(0o755)
    model = tmp_path / "ggml-tiny.bin"
    model.write_bytes(b"\x00" * 1024)

    monkeypatch.setenv("KEMET_LOCAL_STT_BIN", str(binary))
    monkeypatch.setenv("KEMET_LOCAL_STT_MODEL", str(model))

    assert local_stt.available() is True
    assert rules.local_engine_available() is True


def test_without_the_engine_the_rule_says_there_is_none(monkeypatch, tmp_path):
    from app import local_stt

    monkeypatch.setenv("KEMET_LOCAL_STT_BIN", str(tmp_path / "missing"))
    monkeypatch.setenv("KEMET_LOCAL_STT_MODEL", str(tmp_path / "missing.bin"))

    assert local_stt.available() is False
    assert rules.local_engine_available() is False


def test_a_local_engine_keeps_the_audio_on_the_device(monkeypatch, tmp_path):
    """مع محرك محلي، القرار «local» — ومفيش أي إرسال لبرّه."""
    from app import local_stt

    binary = tmp_path / "whisper-cli"
    binary.write_text("#!/bin/sh\necho 'مراجعة النحو'\n")
    binary.chmod(0o755)
    model = tmp_path / "ggml-tiny.bin"
    model.write_bytes(b"\x00" * 1024)
    monkeypatch.setenv("KEMET_LOCAL_STT_BIN", str(binary))
    monkeypatch.setenv("KEMET_LOCAL_STT_MODEL", str(model))

    from app import transcribe as app_transcribe

    verdict = app_transcribe._privacy_verdict(_ogg(6.0), "audio/ogg")
    assert verdict.allowed is True
    assert verdict.where == "local"
    assert local_stt.available() is True
