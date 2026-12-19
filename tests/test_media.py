"""Media: validation, storage, provider adapters, delivery and inbound."""

import json
import uuid
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import httpx
import pytest
import pytest_asyncio
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import text

from app import config as config_module
from app import media_api
from app.adapters.telegram import TelegramAdapter
from app.adapters.whatsapp import WhatsAppAdapter
from app.db import get_session
from app.media import MediaError, MediaStore, media_payload, validate
from app.outbox_worker import OutboxWorker
from app.security import get_current_user

from tests.test_integration_outbox_flow import (
    FakeSecretResolver,
    create_approved_outbox,
    seed_connector,
)
from tests.test_whatsapp_webhook_flow import (
    inbound_payload,
    meta_signature,
    webhook_client,
)

PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 64
OGG = b"OggS" + b"0" * 64


# ---------------------------------------------------------------------
# Validation and adapters, no database
# ---------------------------------------------------------------------


def test_validation_accepts_real_files_and_rejects_bad_ones():
    validate("image", "image/png", PNG)
    validate("voice", "audio/ogg", OGG)

    with pytest.raises(MediaError):
        validate("image", "image/png", b"not a png at all")  # bytes lie
    with pytest.raises(MediaError):
        validate("image", "image/gif", PNG)  # type not allowed
    with pytest.raises(MediaError):
        validate("image", "image/png", PNG + b"0" * (6 * 1024 * 1024))
    with pytest.raises(MediaError):
        validate("document", "application/x-msdownload", b"MZ" + b"0" * 10)
    with pytest.raises(MediaError):
        validate("image", "image/png", b"")


async def test_telegram_send_media_uses_the_right_method_and_multipart():
    seen = {}

    def handler(request: httpx.Request):
        seen["path"] = request.url.path
        seen["content_type"] = request.headers["content-type"]
        seen["body"] = request.content
        return httpx.Response(
            200,
            json={"ok": True, "result": {"message_id": 77, "chat": {"id": 5}}},
        )

    adapter = TelegramAdapter(
        credential="123:abc",
        client=httpx.AsyncClient(transport=httpx.MockTransport(handler)),
    )

    result = await adapter.send_media(
        recipient_id="5",
        kind="voice",
        data=OGG,
        filename="v.ogg",
        mime_type="audio/ogg",
    )
    assert result["accepted"] and result["provider_message_id"] == "77"
    assert seen["path"].endswith("/sendVoice")
    assert seen["content_type"].startswith("multipart/form-data")
    assert b'name="voice"' in seen["body"] and OGG in seen["body"]

    await adapter.send_media(
        recipient_id="5",
        kind="image",
        data=PNG,
        filename="p.png",
        mime_type="image/png",
        caption="كابشن",
    )
    assert seen["path"].endswith("/sendPhoto")
    assert "كابشن".encode() in seen["body"]


async def test_whatsapp_send_media_uploads_then_sends_by_media_id():
    calls = []

    def handler(request: httpx.Request):
        calls.append(request)
        if request.url.path.endswith("/media"):
            return httpx.Response(200, json={"id": "MEDIA-1"})
        return httpx.Response(200, json={"messages": [{"id": "wamid.OUT"}]})

    adapter = WhatsAppAdapter(
        credential=json.dumps(
            {"access_token": "tok", "phone_number_id": "111"}
        ),
        client=httpx.AsyncClient(transport=httpx.MockTransport(handler)),
    )

    result = await adapter.send_media(
        recipient_id="201000000000",
        kind="document",
        data=b"%PDF-1.4 test",
        filename="جدول.pdf",
        mime_type="application/pdf",
        caption="الجدول",
    )

    assert result["provider_message_id"] == "wamid.OUT"
    assert calls[0].url.path.endswith("/111/media")
    assert calls[0].headers["content-type"].startswith("multipart/form-data")
    body = json.loads(calls[1].content)
    assert body["type"] == "document"
    assert body["document"]["id"] == "MEDIA-1"
    assert body["document"]["caption"] == "الجدول"


async def test_whatsapp_voice_is_sent_as_audio_without_caption():
    calls = []

    def handler(request: httpx.Request):
        calls.append(request)
        if request.url.path.endswith("/media"):
            return httpx.Response(200, json={"id": "M2"})
        return httpx.Response(200, json={"messages": [{"id": "wamid.V"}]})

    adapter = WhatsAppAdapter(
        credential=json.dumps({"access_token": "t", "phone_number_id": "1"}),
        client=httpx.AsyncClient(transport=httpx.MockTransport(handler)),
    )
    await adapter.send_media(
        recipient_id="201000000000",
        kind="voice",
        data=OGG,
        filename="v.ogg",
        mime_type="audio/ogg",
        caption="ignored",
    )
    body = json.loads(calls[1].content)
    assert body["type"] == "audio" and body["audio"] == {"id": "M2"}


async def test_whatsapp_upload_failure_is_a_definite_not_sent():
    from app.adapters.errors import ProviderError

    def handler(request: httpx.Request):
        raise httpx.ConnectError("down")

    adapter = WhatsAppAdapter(
        credential=json.dumps({"access_token": "t", "phone_number_id": "1"}),
        client=httpx.AsyncClient(transport=httpx.MockTransport(handler)),
    )
    with pytest.raises(ProviderError) as info:
        await adapter.send_media(
            recipient_id="201000000000",
            kind="image",
            data=PNG,
            filename="p.png",
            mime_type="image/png",
        )
    assert info.value.definitive


# ---------------------------------------------------------------------
# With the database
# ---------------------------------------------------------------------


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


@pytest.fixture
def data_dir(tmp_path, monkeypatch):
    monkeypatch.setattr(config_module.settings, "data_dir", str(tmp_path))
    monkeypatch.setattr(media_api, "settings", config_module.settings)
    return str(tmp_path)


class MediaFakeAdapter:
    def __init__(self):
        self.sent = []

    async def send_media(self, **kwargs):
        self.sent.append(kwargs)
        return {"accepted": True, "provider_message_id": "fake-media-1"}


def make_worker(db_session_factory, adapter):
    return OutboxWorker(
        db_session_factory,
        adapter_factory=lambda *, provider, credential: adapter,
        secret_resolver=FakeSecretResolver(),
    )


async def saved_media(db_session, identities, data_dir, kind="image", mime="image/png", data=PNG):
    await seed_connector(db_session, identities)
    record = await MediaStore(db_session, data_dir=data_dir).save(
        owner_id=identities["owner_id"],
        kind=kind,
        filename="x.png",
        mime_type=mime,
        data=data,
    )
    await db_session.commit()
    return record


async def outbox_row(db_session, outbox_id):
    return (
        await db_session.execute(
            text(
                "SELECT status, delivery_outcome FROM kemet_connector_outbox "
                "WHERE id = :id"
            ),
            {"id": outbox_id},
        )
    ).mappings().first()


async def test_approved_media_draft_is_delivered_with_the_exact_bytes(
    db_session, db_session_factory, identities, data_dir
):
    record = await saved_media(db_session, identities, data_dir)
    outbox_id = await create_approved_outbox(
        db_session,
        identities,
        message_kind="image",
        payload=media_payload(record, "شوف الصورة"),
    )
    adapter = MediaFakeAdapter()

    assert await make_worker(db_session_factory, adapter).run_once() is True

    assert len(adapter.sent) == 1
    sent = adapter.sent[0]
    assert sent["kind"] == "image" and sent["data"] == PNG
    assert sent["caption"] == "شوف الصورة"
    assert (await outbox_row(db_session, outbox_id))["status"] == "sent"


async def test_a_file_changed_after_approval_is_not_sent(
    db_session, db_session_factory, identities, data_dir
):
    record = await saved_media(db_session, identities, data_dir)
    outbox_id = await create_approved_outbox(
        db_session,
        identities,
        message_kind="image",
        payload=media_payload(record, None),
    )
    from pathlib import Path

    (Path(data_dir) / "media" / record["storage_name"]).write_bytes(
        PNG + b"tampered"
    )
    adapter = MediaFakeAdapter()

    await make_worker(db_session_factory, adapter).run_once()

    assert adapter.sent == []
    assert (await outbox_row(db_session, outbox_id))["status"] != "sent"


async def test_media_outside_the_24h_window_is_refused_like_text(
    db_session, db_session_factory, identities, data_dir
):
    record = await saved_media(db_session, identities, data_dir)
    await db_session.execute(
        text(
            "UPDATE kemet_trusted_recipients "
            "SET service_window_expires_at = :t WHERE id = :id"
        ),
        {
            "t": datetime.now(timezone.utc) - timedelta(hours=1),
            "id": identities["recipient_id"],
        },
    )
    await db_session.commit()
    outbox_id = await create_approved_outbox(
        db_session,
        identities,
        message_kind="image",
        payload=media_payload(record, None),
    )
    adapter = MediaFakeAdapter()

    await make_worker(db_session_factory, adapter).run_once()

    assert adapter.sent == []
    assert (await outbox_row(db_session, outbox_id))["status"] != "sent"


@pytest.fixture
def client(db_session_factory, identities, data_dir):
    app = FastAPI()
    app.include_router(media_api.router)

    async def _session():
        async with db_session_factory() as session:
            yield session

    app.dependency_overrides[get_session] = _session
    app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(
        id=identities["owner_id"], user_id=identities["owner_id"]
    )
    return TestClient(app, raise_server_exceptions=False)


async def test_upload_then_draft_then_approve_flow(
    db_session, identities, client
):
    await seed_connector(db_session, identities)
    await db_session.commit()

    bad = client.post(
        "/api/media",
        data={"kind": "image"},
        files={"file": ("fake.png", b"not an image", "image/png")},
    )
    assert bad.status_code == 422

    up = client.post(
        "/api/media",
        data={"kind": "image"},
        files={"file": ("../../etc/pic.png", PNG, "image/png")},
    )
    assert up.status_code == 201, up.text
    meta = up.json()
    assert "/" not in meta["filename"] and ".." not in meta["filename"]

    draft = client.post(
        f"/api/conversations/{identities['recipient_id']}/media-draft",
        json={"media_id": meta["id"], "caption": "تفضل"},
    )
    assert draft.status_code == 201, draft.text
    body = draft.json()
    assert body["message_kind"] == "image" and body["status"] == "draft"

    row = await outbox_row(db_session, uuid.UUID(body["id"]))
    assert row["status"] == "draft"  # nothing sends before approval

    # Voice cannot carry a caption.
    voice = client.post(
        "/api/media",
        data={"kind": "voice"},
        files={"file": ("v.ogg", OGG, "audio/ogg")},
    ).json()
    refused = client.post(
        f"/api/conversations/{identities['recipient_id']}/media-draft",
        json={"media_id": voice["id"], "caption": "no"},
    )
    assert refused.status_code == 422

    stranger = client.post(
        f"/api/conversations/{uuid.uuid4()}/media-draft",
        json={"media_id": meta["id"]},
    )
    assert stranger.status_code == 404


async def test_inbound_whatsapp_image_is_recorded_with_type_mime_and_caption(
    db_session, db_session_factory, identities
):
    await seed_connector(db_session, identities, set_consent=False)
    await db_session.commit()

    payload = inbound_payload(message_id="wamid.IMG1")
    message = payload["entry"][0]["changes"][0]["value"]["messages"][0]
    message["type"] = "image"
    message.pop("text")
    message["image"] = {
        "id": "PROVIDER-MEDIA-9",
        "mime_type": "image/jpeg",
        "sha256": "abc",
        "caption": "ده جدولي",
    }
    raw = json.dumps(payload, separators=(",", ":")).encode()

    client = webhook_client(db_session_factory)
    response = client.post(
        "/webhooks/whatsapp",
        content=raw,
        headers={
            "X-Hub-Signature-256": meta_signature(raw),
            "Content-Type": "application/json",
        },
    )
    assert response.status_code == 200
    assert response.json()["counts"]["recorded"] == 1

    row = (
        await db_session.execute(
            text(
                "SELECT message_kind, body, media_mime, provider_media_id "
                "FROM kemet_inbound_messages WHERE provider_message_id = :p"
            ),
            {"p": "wamid.IMG1"},
        )
    ).mappings().first()
    assert row["message_kind"] == "image"
    assert row["body"] == "ده جدولي"
    assert row["media_mime"] == "image/jpeg"
    assert row["provider_media_id"] == "PROVIDER-MEDIA-9"


def test_telegram_extract_media_reads_photo_voice_and_document():
    from app.telegram_webhook import extract_media

    photo = extract_media(
        {"photo": [{"file_id": "a", "file_size": 10}, {"file_id": "b", "file_size": 99}]}
    )
    assert photo["kind"] == "image" and photo["byte_size"] == 99

    voice = extract_media({"voice": {"file_id": "v", "file_size": 5, "mime_type": "audio/ogg"}})
    assert voice["kind"] == "voice"

    doc = extract_media(
        {"document": {"file_id": "d", "file_name": "a.pdf", "mime_type": "application/pdf", "file_size": 7}}
    )
    assert doc["filename"] == "a.pdf" and doc["byte_size"] == 7
    assert extract_media({"text": "hi"}) is None
