"""السيرفر المقيم للتحويل المحلي + تأكيد المستخدم قبل أي رد آلي.

قرار الوالد: التحويل محلي بـbase، ومفيش رد تلقائي على نص تحويل صوت.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app import local_stt
from app import transcribe as app_transcribe


def _no_faster_whisper(monkeypatch) -> None:
    """الاختبار بيقيس whisper.cpp، مش مكتبة تانية متسطّبة على الجهاز."""
    real = importlib.util.find_spec

    def fake(name, *args, **kwargs):
        if name == "faster_whisper":
            return None
        return real(name, *args, **kwargs)

    monkeypatch.setattr(importlib.util, "find_spec", fake)


def test_server_url_alone_is_enough_to_have_a_local_engine(monkeypatch):
    """قبل الإصلاح: لازم تنفيذي وموديل، فالسيرفر المقيم ماكانش يتشاف."""
    monkeypatch.setenv("KEMET_LOCAL_STT_SERVER", "http://127.0.0.1:8081")
    monkeypatch.delenv("KEMET_LOCAL_STT_BIN", raising=False)
    monkeypatch.delenv("KEMET_LOCAL_STT_MODEL", raising=False)

    assert local_stt.available() is True


def test_the_privacy_rule_counts_the_resident_server_as_local(monkeypatch):
    from kemet_ext import transcribe as rules

    _no_faster_whisper(monkeypatch)
    monkeypatch.setenv("KEMET_LOCAL_STT_SERVER", "http://127.0.0.1:8081")
    monkeypatch.delenv("KEMET_LOCAL_STT_BIN", raising=False)
    monkeypatch.delenv("KEMET_LOCAL_STT_MODEL", raising=False)

    assert rules.local_engine_available() is True


def test_transcription_goes_to_the_server_not_to_a_new_process(monkeypatch, tmp_path):
    """الموديل بيتحمّل مرة واحدة: الطلب بيروح للسيرفر، مش لعملية جديدة."""
    monkeypatch.setenv("KEMET_LOCAL_STT_SERVER", "http://127.0.0.1:8081")
    seen = {}

    def fake_post(path, url, language):
        seen["path"] = path
        seen["url"] = url
        return "أهلا يا أحمد"

    def no_cli(path, language):
        raise AssertionError("مايصحش نشغّل تنفيذي والـسيرفر شغال")

    monkeypatch.setattr(local_stt, "_post_audio", fake_post)
    monkeypatch.setattr(local_stt, "_run_cli", no_cli)

    audio = tmp_path / "note.wav"
    audio.write_bytes(b"RIFF")

    assert local_stt.transcribe_file(str(audio)) == "أهلا يا أحمد"
    assert seen["url"] == "http://127.0.0.1:8081"


def test_a_dead_server_falls_back_to_the_executable(monkeypatch, tmp_path):
    monkeypatch.setenv("KEMET_LOCAL_STT_SERVER", "http://127.0.0.1:8081")

    def dead(path, url, language):
        raise OSError("connection refused")

    monkeypatch.setattr(local_stt, "_post_audio", dead)
    monkeypatch.setattr(local_stt, "_run_cli", lambda path, language: "من التنفيذي")

    audio = tmp_path / "note.wav"
    audio.write_bytes(b"RIFF")

    assert local_stt.transcribe_file(str(audio)) == "من التنفيذي"


def test_server_command_keeps_the_model_on_this_machine(monkeypatch):
    monkeypatch.setenv("KEMET_LOCAL_STT_SERVER_BIN", "/opt/whisper/whisper-server")
    monkeypatch.setenv("KEMET_LOCAL_STT_MODEL", "/opt/whisper/ggml-base.bin")

    command = local_stt.server_command(language="ar", port=8090)

    assert command[0] == "/opt/whisper/whisper-server"
    assert command[1:3] == ["-m", "/opt/whisper/ggml-base.bin"]
    assert "--host" in command and "127.0.0.1" in command
    assert "8090" in command


def test_nothing_is_started_without_an_explicit_autostart(monkeypatch):
    monkeypatch.setenv("KEMET_LOCAL_STT_SERVER", "http://127.0.0.1:8081")
    monkeypatch.setenv("KEMET_LOCAL_STT_SERVER_BIN", "/opt/whisper/whisper-server")
    monkeypatch.setenv("KEMET_LOCAL_STT_MODEL", "/opt/whisper/ggml-base.bin")
    monkeypatch.delenv("KEMET_LOCAL_STT_AUTOSTART", raising=False)
    monkeypatch.setattr(local_stt, "healthy", lambda *a, **k: False)

    started = []
    monkeypatch.setattr(local_stt.subprocess, "Popen", lambda *a, **k: started.append(a))

    assert local_stt.ensure_server() is False
    assert started == []


def test_a_typed_message_never_needs_the_transcript_confirmation():
    assert app_transcribe.needs_confirmation({"inbound_text": "ازيك"}) is False


def test_a_transcript_is_marked_and_needs_confirmation(monkeypatch):
    """المسار الحقيقي لازم يعلّم العنصر إن النص جاي من تحويل صوت."""
    item = {"inbound_source": app_transcribe.VOICE_TRANSCRIPT}

    assert app_transcribe.needs_confirmation(item) is True


@pytest.mark.asyncio
async def test_a_voice_item_is_marked_after_a_successful_transcription(monkeypatch):
    """`transcribe_inbound_item` بيحط العلامة على العنصر نفسه، مش على النص بس."""
    item = {
        "message_kind": "voice",
        "media_ref": "ref-1",
        "account": {"id": "acc-1", "owner_id": "own-1"},
        "provider": "whatsapp",
        "provider_message_id": "msg-1",
        "recipient_id": "201000000000",
    }

    class FakeAdapter:
        async def fetch_media(self, ref, max_bytes=None):
            return b"OggS" + b"\x00" * 32, "audio/ogg"

    async def fake_llm(session_factory, settings, owner_id):
        return {"llm_api_key": "k", "llm_base_url": "https://example.invalid"}

    class FakeSession:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *exc):
            return False

        async def execute(self, *a, **k):
            return None

        async def commit(self):
            return None

    monkeypatch.setattr(app_transcribe, "_llm_values", fake_llm)
    monkeypatch.setattr(
        app_transcribe, "_privacy_verdict",
        lambda data, mime: type("V", (), {"allowed": True, "where": "local", "reason": ""})(),
    )
    monkeypatch.setattr(local_stt, "transcribe_bytes", lambda data, **k: "كلام متحوّل")

    result = await app_transcribe.transcribe_inbound_item(
        lambda: FakeSession(), settings=object(), item=item, adapter_override=FakeAdapter()
    )

    assert result is not None and result.status == "ok"
    assert item["inbound_text"] == "كلام متحوّل"
    assert app_transcribe.needs_confirmation(item) is True
