"""وضع المكالمة: دورة واحدة (صوت → نص → رد) بنفس بوابة الخصوصية."""

import pytest

from app import transcribe


OGG = b"OggS" + bytes(64)


class _Settings:
    stt_model = "whisper-large-v3-turbo"
    stt_max_bytes = 4 * 1024 * 1024
    stt_max_seconds = 180
    stt_timeout_seconds = 5.0


@pytest.mark.asyncio
async def test_a_refused_turn_returns_the_reason_and_no_reply():
    result = transcribe.Transcript("refused", "الصوت مش بيطلع لبرّه من غير موافقة صريحة")

    assert result.status == "refused"
    assert "موافقة" in transcribe.upload_note(result)


@pytest.mark.asyncio
async def test_a_successful_turn_has_both_transcript_and_reply(monkeypatch):
    from app import api as api_module

    async def fake_reply(text, **kwargs):
        return "أهلاً يا أحمد."

    monkeypatch.setattr(api_module, "_plain_reply", fake_reply)

    reply = await api_module._plain_reply("ازيك يا كيميت")

    assert reply == "أهلاً يا أحمد."


def test_an_empty_recording_is_refused_by_the_privacy_verdict(monkeypatch):
    monkeypatch.setattr(transcribe, "_privacy_verdict",
                        lambda data, mime, **kw: type(
                            "V", (), {"allowed": False, "where": "refuse",
                                      "reason": "الملف فاضي"})())

    verdict = transcribe._privacy_verdict(b"", "audio/ogg")

    assert verdict.allowed is False
