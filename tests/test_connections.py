"""Credentials from the settings screen, checks, status, Telegram text, pairing."""

import time
import hashlib
import hmac
import json
import uuid
from types import SimpleNamespace

import httpx
import pytest
import pytest_asyncio
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import text

from app import connections_api, telegram_webhook, whatsapp_webhook
from app.adapters.vault import SecretResolutionError
from app.brain.drafting import BrainService
from app.db import get_session
from app.provider_credentials import ComposedSecretResolver, ProviderCredentials
from app.security import get_current_user

from tests.test_integration_outbox_flow import seed_connector

TG_TOKEN = "123456:ABC_SECRET_tg_token"
WA_TOKEN = "EAAG_SECRET_wa_token"
APP_SECRET = "app_secret_value"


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
def env_settings(tmp_path):
    return SimpleNamespace(
        llm_base_url="", llm_model="", llm_api_key="",
        data_dir=str(tmp_path), settings_secret="",
        telegram_webhook_secret=None, meta_app_secret=None, meta_verify_token=None,
        max_request_bytes=2 * 1024 * 1024,
        stt_model="m", stt_max_bytes=1000000, stt_max_seconds=60,
        stt_timeout_seconds=5.0,
    )


def fake_providers(monkeypatch, *, telegram_ok=True, whatsapp_ok=True):
    seen = []

    def handler(request: httpx.Request):
        seen.append(str(request.url))
        url = str(request.url)
        if "api.telegram.org" in url and url.endswith("/getMe"):
            if telegram_ok:
                return httpx.Response(200, json={"ok": True, "result": {"id": 777, "username": "kemet_bot"}})
            return httpx.Response(401, json={"ok": False, "description": f"Unauthorized {TG_TOKEN}"})
        if url.endswith("/setWebhook"):
            return httpx.Response(200, json={"ok": True})
        if "graph.facebook.com" in url:
            if whatsapp_ok:
                return httpx.Response(200, json={"display_phone_number": "+1 555 000", "id": "1"})
            return httpx.Response(400, json={"error": {"message": f"bad {WA_TOKEN}", "code": 190}})
        return httpx.Response(404, json={})

    monkeypatch.setattr(
        connections_api,
        "_http",
        lambda: httpx.AsyncClient(transport=httpx.MockTransport(handler)),
    )
    return seen


@pytest.fixture
def client(db_session_factory, identities, env_settings, monkeypatch):
    monkeypatch.setattr(connections_api, "settings", env_settings)
    app = FastAPI()
    app.include_router(connections_api.router)

    async def _session():
        async with db_session_factory() as session:
            yield session

    app.dependency_overrides[get_session] = _session
    app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(
        id=identities["owner_id"], user_id=identities["owner_id"]
    )
    return TestClient(app, raise_server_exceptions=False)


async def owner(session, identities):
    await session.execute(
        text("INSERT INTO kemet_users (id) VALUES (:o) ON CONFLICT (id) DO NOTHING"),
        {"o": identities["owner_id"]},
    )
    await session.commit()


async def test_telegram_token_saved_encrypted_checked_and_never_returned(
    db_session, identities, client, monkeypatch
):
    await owner(db_session, identities)
    fake_providers(monkeypatch)
    response = client.put("/api/settings/telegram", json={"bot_token": TG_TOKEN})
    assert response.status_code == 200
    assert TG_TOKEN not in response.text
    data = response.json()
    assert data["check"]["ok"] is True and data["check"]["username"] == "kemet_bot"
    assert data["telegram"]["has_bot_token"] and data["telegram"]["has_webhook_secret"]
    assert TG_TOKEN not in client.get("/api/settings/connections").text

    rows = (await db_session.execute(text("SELECT value_enc FROM kemet_provider_credentials"))).all()
    assert rows and all(TG_TOKEN not in r[0] for r in rows)
    account = (
        await db_session.execute(
            text("SELECT external_account_id, credential_ref, status FROM kemet_connector_accounts WHERE provider='telegram'")
        )
    ).mappings().first()
    assert account["external_account_id"] == "777"
    assert account["credential_ref"] == f"db://telegram/{identities['owner_id']}"

    status = client.get("/api/status").json()
    assert status["telegram"]["connected"] is True
    assert status["whatsapp"]["connected"] is False
    assert status["worker"]["running"] is False
    assert any("worker" in m for m in status["missing"])


async def test_bad_token_reports_a_hint_and_scrubs_the_secret(
    db_session, identities, client, monkeypatch
):
    await owner(db_session, identities)
    fake_providers(monkeypatch, telegram_ok=False)
    response = client.put("/api/settings/telegram", json={"bot_token": TG_TOKEN})
    assert TG_TOKEN not in response.text
    assert response.json()["check"]["ok"] is False
    assert client.get("/api/status").json()["telegram"]["connected"] is False
    tested = client.post("/api/settings/telegram/test")
    assert tested.json()["ok"] is False and TG_TOKEN not in tested.text


async def test_whatsapp_fields_check_and_webhook_readiness(
    db_session, identities, client, monkeypatch
):
    await owner(db_session, identities)
    fake_providers(monkeypatch)
    response = client.put(
        "/api/settings/whatsapp",
        json={"access_token": WA_TOKEN, "phone_number_id": "1234567890"},
    )
    assert response.status_code == 200 and WA_TOKEN not in response.text
    assert response.json()["check"]["ok"] is True
    assert response.json()["whatsapp"]["phone_number_id"] == "1234567890"

    tested = client.post("/api/settings/whatsapp/test").json()
    assert tested["ok"] and tested["webhook_ready"] is False
    status = client.get("/api/status").json()
    assert status["whatsapp"]["connected"] is True
    assert any("App secret" in m for m in status["missing"])

    client.put("/api/settings/whatsapp", json={"app_secret": APP_SECRET, "verify_token": "vt"})
    assert client.post("/api/settings/whatsapp/test").json()["webhook_ready"] is True

    bad = client.put("/api/settings/whatsapp", json={"phone_number_id": "12ab"})
    assert bad.status_code == 422


async def test_brain_on_and_last_inbound_show_in_status(
    db_session, identities, client, env_settings
):
    await seed_connector(db_session, identities, set_consent=False)
    await db_session.commit()
    env_settings.llm_base_url = "https://x/v1"
    env_settings.llm_model = "m"
    env_settings.llm_api_key = "k"
    assert client.get("/api/status").json()["brain"]["on"] is True
    assert client.get("/api/status").json()["last_inbound_at"] is None
    await db_session.execute(
        text(
            "INSERT INTO kemet_inbound_messages (owner_id, connector_account_id, recipient_id, provider, provider_message_id, body) "
            "VALUES (:o, :a, :r, 'whatsapp', 'x1', 'hi')"
        ),
        {"o": identities["owner_id"], "a": identities["account_id"], "r": identities["recipient_id"]},
    )
    await db_session.commit()
    assert client.get("/api/status").json()["last_inbound_at"]
    await db_session.execute(text("INSERT INTO kemet_worker_heartbeat (id, beat_at) VALUES (1, now())"))
    await db_session.commit()
    assert client.get("/api/status").json()["worker"]["running"] is True


async def test_resolver_reads_saved_credentials_then_environment(
    db_session, db_session_factory, identities, env_settings, monkeypatch
):
    await owner(db_session, identities)
    creds = ProviderCredentials(db_session, app_settings=env_settings)
    await creds.save(identities["owner_id"], "telegram", {"bot_token": TG_TOKEN})
    await creds.save(
        identities["owner_id"], "whatsapp",
        {"access_token": WA_TOKEN, "phone_number_id": "99"},
    )
    await db_session.commit()
    resolver = ComposedSecretResolver(db_session_factory, env_settings)
    assert await resolver.resolve(f"db://telegram/{identities['owner_id']}") == TG_TOKEN
    wa = json.loads(await resolver.resolve(f"db://whatsapp/{identities['owner_id']}"))
    assert wa["access_token"] == WA_TOKEN and wa["phone_number_id"] == "99"
    monkeypatch.setenv("KEMET_SECRET_X", "envvalue")
    assert await resolver.resolve("env://KEMET_SECRET_X") == "envvalue"
    with pytest.raises(SecretResolutionError):
        await resolver.resolve(f"db://telegram/{uuid.uuid4()}")


def sign(raw: bytes, secret: str) -> str:
    return "sha256=" + hmac.new(secret.encode(), raw, hashlib.sha256).hexdigest()


async def test_whatsapp_webhook_accepts_the_secret_saved_in_the_app(
    db_session, db_session_factory, identities, env_settings
):
    await owner(db_session, identities)
    creds = ProviderCredentials(db_session, app_settings=env_settings)
    await creds.save(
        identities["owner_id"], "whatsapp",
        {"app_secret": APP_SECRET, "verify_token": "my-verify"},
    )
    await db_session.commit()

    app = FastAPI()
    app.include_router(whatsapp_webhook.router)
    app.state.session_factory = db_session_factory
    app.state.settings = env_settings
    client = TestClient(app)

    ok = client.get(
        "/webhooks/whatsapp",
        params={"hub.mode": "subscribe", "hub.verify_token": "my-verify", "hub.challenge": "42"},
    )
    assert ok.status_code == 200 and ok.text == "42"
    assert client.get(
        "/webhooks/whatsapp",
        params={"hub.mode": "subscribe", "hub.verify_token": "nope", "hub.challenge": "42"},
    ).status_code == 403

    raw = json.dumps({"object": "whatsapp_business_account", "entry": []}).encode()
    good = client.post("/webhooks/whatsapp", content=raw, headers={"X-Hub-Signature-256": sign(raw, APP_SECRET)})
    assert good.status_code == 200
    bad = client.post("/webhooks/whatsapp", content=raw, headers={"X-Hub-Signature-256": sign(raw, "wrong")})
    assert bad.status_code == 401


async def test_unknown_whatsapp_sender_becomes_a_pending_contact_then_confirmed(
    db_session, db_session_factory, identities, env_settings, client
):
    from tests.test_whatsapp_webhook_flow import inbound_payload, meta_signature, webhook_client

    await seed_connector(db_session, identities, set_consent=False)
    await db_session.commit()
    payload = inbound_payload(sender="201000000009", message_id="wamid.UNK1")
    raw = json.dumps(payload, separators=(",", ":")).encode()
    response = webhook_client(db_session_factory).post(
        "/webhooks/whatsapp",
        content=raw,
        headers={"X-Hub-Signature-256": meta_signature(raw), "Content-Type": "application/json"},
    )
    assert response.status_code == 200 and response.json()["counts"]["unmatched"] == 1

    items = client.get("/api/contacts/pending").json()["items"]
    assert [i["sender_id"] for i in items] == ["201000000009"]
    confirmed = client.post(f"/api/contacts/pending/{items[0]['id']}/confirm")
    assert confirmed.status_code == 200
    recipient = (
        await db_session.execute(
            text("SELECT verified_at, whatsapp_opt_in_at, service_window_expires_at FROM kemet_trusted_recipients WHERE provider_recipient_id='201000000009'")
        )
    ).mappings().first()
    assert recipient["verified_at"] and recipient["whatsapp_opt_in_at"]
    assert client.get("/api/contacts/pending").json()["items"] == []


async def test_telegram_text_from_a_verified_chat_is_drafted_and_unknown_is_not(
    db_session, db_session_factory, identities, env_settings, client, monkeypatch
):
    await owner(db_session, identities)
    fake_providers(monkeypatch)
    client.put("/api/settings/telegram", json={"bot_token": TG_TOKEN})
    secret = (await ProviderCredentials(db_session, app_settings=env_settings).get_all(
        identities["owner_id"], "telegram"))["webhook_secret"]
    account_id = (await db_session.execute(
        text("SELECT id FROM kemet_connector_accounts WHERE provider='telegram'"))).scalar_one()

    monkeypatch.setattr(telegram_webhook, "settings", env_settings)
    drafted = []

    async def spy(self, **kwargs):
        drafted.append((kwargs["provider"], kwargs["inbound_text"]))
        return {"status": "drafted"}

    monkeypatch.setattr(BrainService, "draft_for_inbound", spy)

    app = FastAPI()
    app.include_router(telegram_webhook.router)
    app.state.session_factory = db_session_factory
    app.state.settings = env_settings

    async def _session():
        async with db_session_factory() as s:
            yield s

    app.dependency_overrides[get_session] = _session
    tg = TestClient(app)

    def update(uid, chat, text_):
        return {"update_id": uid, "message": {
            "message_id": uid, "date": int(time.time()), "text": text_,
            "chat": {"id": chat, "type": "private"},
            "from": {"id": chat, "first_name": "Ahmed"}}}

    def post(body, sec):
        return tg.post("/webhooks/telegram", json=body,
                       headers={"X-Telegram-Bot-Api-Secret-Token": sec})

    assert post(update(1, 555, "ازيك"), "wrong").status_code == 401

    r = post(update(2, 555, "ازيك"), secret)
    assert r.status_code == 200 and r.json()["drafting"] == "unknown_sender"
    assert drafted == []
    pending = client.get("/api/contacts/pending").json()["items"]
    assert pending[0]["sender_id"] == "555" and pending[0]["display_name"] == "Ahmed"
    client.post(f"/api/contacts/pending/{pending[0]['id']}/confirm")

    r = post(update(3, 555, "عايز اذاكر"), secret)
    assert r.json()["drafting"] == "drafted"
    assert drafted == [("telegram", "عايز اذاكر")]
    row = (await db_session.execute(
        text("SELECT message_kind, body FROM kemet_inbound_messages WHERE provider='telegram'"))).mappings().first()
    assert row["message_kind"] == "text" and row["body"] == "عايز اذاكر"

    # A retry of the same update is a duplicate, not a second draft.
    assert post(update(3, 555, "عايز اذاكر"), secret).json().get("duplicate") is True

    # Group chats are never answered.
    group = update(4, -100, "hi")
    group["message"]["chat"]["type"] = "group"
    assert post(group, secret).json().get("drafting") is None
    assert len(drafted) == 1


async def test_known_public_address_connects_telegram_on_save(
    db_session, identities, client, env_settings, monkeypatch
):
    await owner(db_session, identities)
    seen = fake_providers(monkeypatch)
    env_settings.suggested_public_url = "https://<your-deployment>"
    response = client.put("/api/settings/telegram", json={"bot_token": TG_TOKEN})
    body = response.json()
    assert TG_TOKEN not in response.text
    assert body["check"]["webhook"]["ok"] is True
    assert body["suggested_public_url"] == "https://<your-deployment>"
    assert any(u.endswith("/setWebhook") for u in seen)


def test_suggested_public_url_prefers_explicit_then_railway():
    from app.config import Settings

    base = dict(KEMET_PUBLIC_URL="", RAILWAY_PUBLIC_DOMAIN="")
    assert Settings.model_construct(public_url="", railway_public_domain="").suggested_public_url == ""
    assert Settings.model_construct(public_url="", railway_public_domain="a.up.railway.app").suggested_public_url == "https://<your-deployment>"
    assert Settings.model_construct(public_url="https://x.example/", railway_public_domain="a.up.railway.app").suggested_public_url == "https://x.example"
    assert Settings.model_construct(public_url="http://x", railway_public_domain="").suggested_public_url == ""


async def test_webhook_connect_uses_the_saved_secret(
    db_session, identities, client, monkeypatch
):
    await owner(db_session, identities)
    seen = fake_providers(monkeypatch)
    client.put("/api/settings/telegram", json={"bot_token": TG_TOKEN})
    assert client.post("/api/settings/telegram/webhook", json={"public_url": "http://x.com"}).status_code == 422
    ok = client.post("/api/settings/telegram/webhook", json={"public_url": "https://kemet.example.com/"})
    assert ok.json()["ok"] is True and TG_TOKEN not in ok.text
    assert any(u.endswith("/setWebhook") for u in seen)
