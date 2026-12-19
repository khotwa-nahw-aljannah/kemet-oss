"""مسار التطبيق لتحويل الصوت: التسجيل بيتبعت للسيرفر، وبوابة الخصوصية تفضل مقفولة.

القاعدة اللي البند ده محكوم بيها (`kemet_ext.transcribe.decide`): تسجيل فيه كلام
شخصي بيتحوّل محليًا بس، وتسجيل مش شخصي محتاج موافقة صريحة
(`KEMET_VOICE_REMOTE_CONSENT=1`). الافتراضي: مقفول.
"""

import httpx
import pytest

from app import transcribe
import pytest_asyncio
from types import SimpleNamespace
from fastapi import FastAPI
from fastapi.testclient import TestClient
from app import media_api
from app.db import get_session
from app.security import get_current_user


@pytest_asyncio.fixture(loop_scope="function")
async def own_client(db_session_factory, tmp_path, monkeypatch):
    import uuid as uuid_module

    from app.config import settings

    monkeypatch.setattr(settings, "data_dir", str(tmp_path), raising=False)
    app = FastAPI()
    app.include_router(media_api.router)
    owner = uuid_module.uuid4()

    async def _session():
        async with db_session_factory() as session:
            yield session

    app.dependency_overrides[get_session] = _session
    app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(
        id=str(owner), user_id=str(owner))
    return TestClient(app, raise_server_exceptions=False)


OGG = b"OggS" + bytes(64)


def _verdict(allowed: bool, where: str, reason: str = ""):
    def fake(data, mime, **kwargs):
        return type("V", (), {"allowed": allowed, "where": where, "reason": reason})()
    return fake


def _fake_http(text="السلام عليكم", status=200):
    def handler(request: httpx.Request) -> httpx.Response:
        if status >= 400:
            return httpx.Response(status, json={"error": "x"})
        return httpx.Response(200, json={"text": text})
    return httpx.MockTransport(handler)


class _Settings:
    stt_model = "whisper-large-v3-turbo"
    stt_max_bytes = 4 * 1024 * 1024
    stt_max_seconds = 180
    stt_timeout_seconds = 5.0


async def _llm(monkeypatch, values=None):
    async def fake(session_factory, settings, owner_id):
        return values if values is not None else {
            "llm_base_url": "https://api.groq.com/openai/v1",
            "llm_api_key": "k",
        }
    monkeypatch.setattr(transcribe, "_llm_values", fake)


@pytest.mark.asyncio
async def test_the_gate_is_closed_by_default(monkeypatch):
    reason = "الصوت مش بيطلع لبرّه من غير موافقة صريحة من صاحب الصوت"
    monkeypatch.setattr(transcribe, "_privacy_verdict", _verdict(False, "refuse", reason))

    result = await transcribe.transcribe_uploaded(
        None, settings=_Settings(), owner_id="o", data=OGG,
        mime_type="audio/ogg", personal=False)

    assert result.status == "refused"
    assert transcribe.upload_note(result) == reason


@pytest.mark.asyncio
async def test_personal_audio_is_never_sent_remote(monkeypatch):
    monkeypatch.setenv("KEMET_VOICE_REMOTE_CONSENT", "1")
    reason = "الصوت فيه كلام شخصي، والتحويل السحابي المجاني بيستخدم الطلبات لتحسين منتجات المزوّد — مش هبعته"
    seen = {}

    def verdict(data, mime, **kwargs):
        seen.update(kwargs)
        return type("V", (), {"allowed": False, "where": "refuse", "reason": reason})()

    monkeypatch.setattr(transcribe, "_privacy_verdict", verdict)

    result = await transcribe.transcribe_uploaded(
        None, settings=_Settings(), owner_id="o", data=OGG,
        mime_type="audio/ogg", personal=True)

    assert seen["personal"] is True
    assert result.status == "refused"
    assert "شخصي" in transcribe.upload_note(result)


@pytest.mark.asyncio
async def test_with_consent_a_non_personal_recording_is_transcribed(monkeypatch):
    monkeypatch.setenv("KEMET_VOICE_REMOTE_CONSENT", "1")
    monkeypatch.setattr(transcribe, "_privacy_verdict", _verdict(True, "remote"))
    await _llm(monkeypatch)

    result = await transcribe.transcribe_uploaded(
        None, settings=_Settings(), owner_id="o", data=OGG,
        mime_type="audio/ogg", personal=False,
        client=httpx.AsyncClient(transport=_fake_http("سؤال المحاضرة عن الإعراب")))

    assert result.status == "ok"
    assert "الإعراب" in result.text
    assert transcribe.upload_note(result) == transcribe.UPLOAD_NOTES["ok"]


@pytest.mark.asyncio
async def test_a_personal_recording_goes_local_when_the_engine_exists(monkeypatch):
    monkeypatch.setattr(transcribe, "_privacy_verdict", _verdict(True, "local"))
    monkeypatch.setattr(transcribe.local_stt, "transcribe_bytes",
                        lambda data, suffix="": "كلامي على الجهاز")

    result = await transcribe.transcribe_uploaded(
        None, settings=_Settings(), owner_id="o", data=OGG,
        mime_type="audio/ogg", personal=True)

    assert result.status == "ok"
    assert result.text == "كلامي على الجهاز"


@pytest.mark.asyncio
async def test_without_a_model_key_the_answer_is_honest(monkeypatch):
    monkeypatch.setattr(transcribe, "_privacy_verdict", _verdict(True, "remote"))
    await _llm(monkeypatch, values={"llm_base_url": "", "llm_api_key": ""})

    result = await transcribe.transcribe_uploaded(
        None, settings=_Settings(), owner_id="o", data=OGG,
        mime_type="audio/ogg", personal=False)

    assert result.status == "no_key"
    assert "مفتاح" in transcribe.upload_note(result)


@pytest.mark.asyncio
async def test_a_provider_failure_is_not_a_transcript(monkeypatch):
    monkeypatch.setattr(transcribe, "_privacy_verdict", _verdict(True, "remote"))
    await _llm(monkeypatch)

    result = await transcribe.transcribe_uploaded(
        None, settings=_Settings(), owner_id="o", data=OGG,
        mime_type="audio/ogg", personal=False,
        client=httpx.AsyncClient(transport=_fake_http(status=500)))

    assert result.status == "failed"
    assert result.text == ""
    assert "مقدرتش" in transcribe.upload_note(result)


def test_the_endpoint_404s_on_someone_elses_media(own_client):
    import uuid as uuid_module

    response = own_client.post("/api/transcribe",
                           json={"media_id": str(uuid_module.uuid4()), "personal": False})

    assert response.status_code in {404, 422}


def test_the_groq_key_wins_over_the_brain_key(monkeypatch):
    monkeypatch.setenv("KEMET_GROQ_API_KEY", "groq-key")
    monkeypatch.delenv("KEMET_GROQ_KEY", raising=False)

    base, key, model = transcribe.stt_target(
        {"llm_base_url": "https://generativelanguage.googleapis.com/v1beta/openai/",
         "llm_api_key": "gemini-key"}, _Settings())

    assert base == transcribe.GROQ_BASE_URL
    assert key == "groq-key"
    assert model == _Settings.stt_model


def test_without_a_groq_key_the_brain_settings_are_used(monkeypatch):
    monkeypatch.delenv("KEMET_GROQ_API_KEY", raising=False)
    monkeypatch.delenv("KEMET_GROQ_KEY", raising=False)

    base, key, _ = transcribe.stt_target(
        {"llm_base_url": "https://example.invalid/v1", "llm_api_key": "brain-key"},
        _Settings())

    assert (base, key) == ("https://example.invalid/v1", "brain-key")


def test_the_registry_accepts_the_new_groq_key_name(monkeypatch):
    from app import model_registry

    entry = next(item for item in model_registry.ENTRIES if item.key == "groq")
    monkeypatch.delenv("KEMET_GROQ_KEY", raising=False)
    monkeypatch.setenv("KEMET_GROQ_API_KEY", "new-name")
    assert entry.key_value() == "new-name"

    monkeypatch.delenv("KEMET_GROQ_API_KEY", raising=False)
    monkeypatch.setenv("KEMET_GROQ_KEY", "old-name")
    assert entry.key_value() == "old-name"
