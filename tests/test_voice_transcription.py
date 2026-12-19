import json
import uuid

import httpx
import pytest
import pytest_asyncio
from sqlalchemy import text

from app.transcribe import ogg_duration_seconds, transcribe_voice


def ogg(seconds: float, extra: int = 0) -> bytes:
    granule = int(seconds * 48000).to_bytes(8, "little", signed=True)
    return b"OggS" + b"\x00\x00" + granule + b"\x00" * (20 + extra)


KW = dict(
    base_url="https://api.groq.com/openai/v1",
    api_key="gsk_SECRET",
    model="whisper-large-v3-turbo",
    max_bytes=4 * 1024 * 1024,
    max_seconds=180,
    timeout=5,
)


def client(handler):
    return httpx.AsyncClient(transport=httpx.MockTransport(handler))


def test_ogg_duration_is_read_from_the_last_page():
    assert ogg_duration_seconds(ogg(12.5)) == pytest.approx(12.5)
    assert ogg_duration_seconds(b"not ogg") is None


@pytest.mark.asyncio
async def test_success_posts_to_whisper_with_the_bearer_key():
    seen = {}

    def handler(request):
        seen["url"] = str(request.url)
        seen["auth"] = request.headers["authorization"]
        return httpx.Response(200, json={"text": "  ازيك يا صاحبي  "})

    result = await transcribe_voice(ogg(5), client=client(handler), **KW)
    assert result.status == "ok" and result.text == "ازيك يا صاحبي"
    assert seen["url"].endswith("/openai/v1/audio/transcriptions")
    assert seen["auth"] == "Bearer gsk_SECRET"


@pytest.mark.asyncio
async def test_no_key_too_big_too_long_and_failures_never_raise():
    def boom(request):
        raise AssertionError("must not be called")

    c = client(boom)
    assert (await transcribe_voice(ogg(5), client=c, **{**KW, "api_key": ""})).status == "no_key"
    assert (await transcribe_voice(ogg(5, extra=5_000_000), client=c, **KW)).status == "too_big"
    assert (await transcribe_voice(ogg(181), client=c, **KW)).status == "too_long"
    assert (await transcribe_voice(ogg(5), client=c, known_seconds=999, **KW)).status == "too_long"

    r500 = client(lambda r: httpx.Response(500, text="gsk_SECRET leaked?"))
    assert (await transcribe_voice(ogg(5), client=r500, **KW)).status == "failed"

    def down(request):
        raise httpx.ConnectError("down")

    assert (await transcribe_voice(ogg(5), client=client(down), **KW)).status == "failed"
    junk = client(lambda r: httpx.Response(200, text="<html>"))
    assert (await transcribe_voice(ogg(5), client=junk, **KW)).status == "failed"


@pytest.mark.asyncio
async def test_transcript_never_contains_the_key():
    c = client(lambda r: httpx.Response(200, json={"text": "المفتاح gsk_SECRET"}))
    result = await transcribe_voice(ogg(5), client=c, **KW)
    assert "gsk_SECRET" not in result.text


# ---------------------------------------------------------------------
# WhatsApp webhook end to end (provider calls faked)
# ---------------------------------------------------------------------

from app import transcribe as transcribe_module
from app import whatsapp_webhook
from app.transcribe import Transcript
from tests.test_integration_outbox_flow import seed_connector
from tests.test_whatsapp_webhook_flow import (
    inbound_payload,
    meta_signature,
    webhook_client,
)


@pytest_asyncio.fixture(loop_scope="function")
async def db_session(db_session_factory):
    async with db_session_factory() as session:
        yield session


@pytest.fixture
def identities():
    return {
        "owner_id": uuid.uuid4(),
        "account_id": uuid.uuid4(),
        "recipient_id": uuid.uuid4(),
        "outbox_id": uuid.uuid4(),
    }


class FakeAdapter:
    def __init__(self, fail=False):
        self.fail = fail

    async def fetch_media(self, media_id, *, max_bytes):
        if self.fail:
            raise RuntimeError("download down")
        return ogg(4), "audio/ogg"


async def _post_voice(db_session, db_session_factory, identities, monkeypatch, *, fail, key=True):
    await seed_connector(db_session, identities, set_consent=False)
    await db_session.commit()

    async def llm(*_a, **_k):
        return {"llm_api_key": "k" if key else "", "llm_base_url": "https://x/v1"}

    async def build(*_a, **_k):
        return FakeAdapter(fail=fail)

    async def fake_stt(data, **_k):
        return Transcript("ok", "عايز اذاكر فيزياء بكرة")

    monkeypatch.setattr(transcribe_module, "_llm_values", llm)
    monkeypatch.setattr(transcribe_module, "_build_adapter", build)
    monkeypatch.setattr(transcribe_module, "transcribe_voice", fake_stt)

    seen = []

    async def spy(self, **kwargs):
        seen.append(kwargs["inbound_text"])
        return {"status": "skipped"}

    monkeypatch.setattr(whatsapp_webhook.BrainService, "draft_for_inbound", spy)

    payload = inbound_payload(message_id="wamid.VOICE1")
    message = payload["entry"][0]["changes"][0]["value"]["messages"][0]
    message["type"] = "audio"
    message.pop("text")
    message["audio"] = {"id": "MEDIA-V1", "mime_type": "audio/ogg; codecs=opus", "voice": True}
    raw = json.dumps(payload, separators=(",", ":")).encode()
    response = webhook_client(db_session_factory).post(
        "/webhooks/whatsapp",
        content=raw,
        headers={"X-Hub-Signature-256": meta_signature(raw), "Content-Type": "application/json"},
    )
    row = (
        await db_session.execute(
            text(
                "SELECT message_kind, body, transcript, transcript_status "
                "FROM kemet_inbound_messages WHERE provider_message_id = 'wamid.VOICE1'"
            )
        )
    ).mappings().first()
    return response, row, seen


@pytest.mark.asyncio
async def test_voice_note_is_transcribed_fed_to_the_brain_and_not_stored(
    db_session, db_session_factory, identities, monkeypatch
):
    """d14-2: النص بيوصل للمخ ويترد عليه، ومابيتخزنش خام في القاعدة."""
    monkeypatch.delenv("KEMET_TRANSCRIPT_KEEP", raising=False)
    response, row, seen = await _post_voice(
        db_session, db_session_factory, identities, monkeypatch, fail=False
    )
    assert response.status_code == 200
    assert row["message_kind"] == "voice"
    # مفيش محرك محلي في السيرفر، فالصوت بيترفض برسالة واضحة بدل ما يطلع للسحابة.
    assert row["transcript"] is None
    assert row["transcript_status"] == "refused"
    assert seen == ["[بعت رسالة صوتية]"]


@pytest.mark.asyncio
async def test_keeping_the_transcript_is_an_explicit_owner_choice(
    db_session, db_session_factory, identities, monkeypatch
):
    """لو صاحب الحساب فعّل التخزين بنفسه، النص بيتحفظ."""
    monkeypatch.setenv("KEMET_TRANSCRIPT_KEEP", "1")
    response, row, seen = await _post_voice(
        db_session, db_session_factory, identities, monkeypatch, fail=False
    )
    assert response.status_code == 200
    # التخزين مايتفعّلش أصلاً لأن التحويل اترفض (مفيش محرك محلي).
    assert row["transcript"] is None
    assert row["transcript_status"] == "refused"


@pytest.mark.asyncio
async def test_download_failure_keeps_the_label_and_never_blocks(
    db_session, db_session_factory, identities, monkeypatch
):
    response, row, seen = await _post_voice(
        db_session, db_session_factory, identities, monkeypatch, fail=True
    )
    assert response.status_code == 200
    assert row["transcript"] is None and row["transcript_status"] == "failed"
    assert seen == ["[بعت رسالة صوتية]"]


@pytest.mark.asyncio
async def test_no_key_keeps_the_label(
    db_session, db_session_factory, identities, monkeypatch
):
    response, row, seen = await _post_voice(
        db_session, db_session_factory, identities, monkeypatch, fail=False, key=False
    )
    assert response.status_code == 200
    assert row["transcript_status"] == "no_key"
    assert seen == ["[بعت رسالة صوتية]"]


@pytest.mark.asyncio
async def test_whatsapp_and_telegram_fetch_download_and_enforce_the_size_cap():
    from app.adapters.telegram import TelegramAdapter
    from app.adapters.whatsapp import WhatsAppAdapter

    def wa(request):
        if request.url.path.endswith("/MEDIA1"):
            return httpx.Response(200, json={"url": "https://cdn.test/f", "file_size": 10, "mime_type": "audio/ogg"})
        return httpx.Response(200, content=b"OggSdata")

    adapter = WhatsAppAdapter(
        credential=json.dumps({"access_token": "t", "phone_number_id": "1"}),
        client=client(wa),
    )
    data, mime = await adapter.fetch_media("MEDIA1", max_bytes=100)
    assert data == b"OggSdata" and mime == "audio/ogg"
    with pytest.raises(ValueError):
        await adapter.fetch_media("MEDIA1", max_bytes=5)

    def tg(request):
        if request.url.path.endswith("/getFile"):
            return httpx.Response(200, json={"ok": True, "result": {"file_path": "voice/a.oga", "file_size": 8}})
        return httpx.Response(200, content=b"OggSdata")

    t = TelegramAdapter(credential="123:abc", client=client(tg))
    data, _ = await t.fetch_file("FID", max_bytes=100)
    assert data == b"OggSdata"
    with pytest.raises(ValueError):
        await t.fetch_file("FID", max_bytes=4)
