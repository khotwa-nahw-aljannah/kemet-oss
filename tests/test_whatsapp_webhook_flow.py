"""WhatsApp webhook verification and inbound ingestion.

These cover the two paths Meta needs before any real message can flow:

  * the GET callback-URL handshake, which the application never answered, so
    the callback URL could not be saved at all;
  * inbound messages, which are the only thing that opens the 24-hour
    service window a free-form reply needs.
"""

import hashlib
import hmac
import json
import uuid
from datetime import datetime, timezone
from types import SimpleNamespace

import pytest
import pytest_asyncio
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.outbox_worker import OutboxWorker
from app.whatsapp_webhook import router as whatsapp_webhook_router

from tests.test_integration_outbox_flow import (
    FakeAdapter,
    FakeSecretResolver,
    create_approved_outbox,
    seed_connector,
)

@pytest_asyncio.fixture(loop_scope="function")
async def db_session(db_session_factory):
    """Own session per test, closed in the test's own event loop."""
    async with db_session_factory() as session:
        yield session


def make_identities():
    return {
        "owner_id": uuid.uuid4(),
        "account_id": uuid.uuid4(),
        "recipient_id": uuid.uuid4(),
        "outbox_id": uuid.uuid4(),
    }


TEST_SECRET = "test-secret"
VERIFY_TOKEN = "test-verify-token"


def webhook_client(db_session_factory, *, verify_token=VERIFY_TOKEN):
    app = FastAPI()
    app.state.session_factory = db_session_factory
    app.state.settings = SimpleNamespace(
        meta_app_secret=TEST_SECRET,
        meta_verify_token=verify_token,
    )
    app.include_router(whatsapp_webhook_router)
    return TestClient(app)


def meta_signature(body: bytes) -> str:
    digest = hmac.new(TEST_SECRET.encode("utf-8"), body, hashlib.sha256).hexdigest()
    return f"sha256={digest}"


def inbound_payload(sender="15551234567", message_id="wamid.INBOUND1"):
    return {
        "object": "whatsapp_business_account",
        "entry": [
            {
                "id": "waba-test",
                "changes": [
                    {
                        "field": "messages",
                        "value": {
                            "messaging_product": "whatsapp",
                            "metadata": {
                                "display_phone_number": "15550001111",
                                "phone_number_id": "test-phone-number-id",
                            },
                            "messages": [
                                {
                                    "from": sender,
                                    "id": message_id,
                                    "timestamp": str(
                                        int(datetime.now(timezone.utc).timestamp())
                                    ),
                                    "type": "text",
                                    "text": {"body": "hello"},
                                }
                            ],
                        },
                    }
                ],
            }
        ],
    }


def test_webhook_get_handshake_returns_challenge(db_session_factory):
    client = webhook_client(db_session_factory)

    response = client.get(
        "/webhooks/whatsapp",
        params={
            "hub.mode": "subscribe",
            "hub.verify_token": VERIFY_TOKEN,
            "hub.challenge": "challenge-12345",
        },
    )

    assert response.status_code == 200
    assert response.text == "challenge-12345"


def test_webhook_get_handshake_rejects_wrong_token(db_session_factory):
    client = webhook_client(db_session_factory)

    response = client.get(
        "/webhooks/whatsapp",
        params={
            "hub.mode": "subscribe",
            "hub.verify_token": "not-the-token",
            "hub.challenge": "challenge-12345",
        },
    )

    assert response.status_code == 403


def test_webhook_get_handshake_refuses_when_token_not_configured(
    db_session_factory,
):
    client = webhook_client(db_session_factory, verify_token=None)

    response = client.get(
        "/webhooks/whatsapp",
        params={
            "hub.mode": "subscribe",
            "hub.verify_token": "anything",
            "hub.challenge": "challenge-12345",
        },
    )

    assert response.status_code == 503


@pytest.mark.asyncio
async def test_inbound_message_opens_service_window_and_allows_reply(
    db_session,
    db_session_factory,
):
    """A user's own message is their opt-in and opens the 24-hour window."""

    ids = make_identities()
    await seed_connector(db_session, ids, set_consent=False)

    client = webhook_client(db_session_factory)
    raw_body = json.dumps(inbound_payload(), separators=(",", ":")).encode("utf-8")

    response = client.post(
        "/webhooks/whatsapp",
        content=raw_body,
        headers={
            "X-Hub-Signature-256": meta_signature(raw_body),
            "Content-Type": "application/json",
        },
    )

    assert response.status_code == 200
    assert response.json()["counts"]["recorded"] == 1

    row = (
        await db_session.execute(
            text(
                """
                SELECT whatsapp_opt_in_at, service_window_expires_at
                FROM kemet_trusted_recipients
                WHERE id = :id
                """
            ),
            {"id": ids["recipient_id"]},
        )
    ).mappings().first()

    assert row["whatsapp_opt_in_at"] is not None
    assert row["service_window_expires_at"] > datetime.now(timezone.utc)

    # With the window open, a free-form text message is no longer refused.
    outbox_id = await create_approved_outbox(db_session, ids)
    adapter = FakeAdapter()

    worker = OutboxWorker(
        db_session_factory,
        adapter_factory=lambda *, provider, credential: adapter,
        secret_resolver=FakeSecretResolver(),
    )

    assert await worker.run_once() is True
    assert adapter.send_count == 1

    outbox = (
        await db_session.execute(
            text(
                "SELECT status, delivery_outcome FROM kemet_connector_outbox "
                "WHERE id = :id"
            ),
            {"id": outbox_id},
        )
    ).mappings().first()

    assert outbox["status"] == "sent"


@pytest.mark.asyncio
async def test_inbound_message_from_unknown_number_is_not_recorded(
    db_session,
    db_session_factory,
):
    ids = make_identities()
    await seed_connector(db_session, ids, set_consent=False)

    client = webhook_client(db_session_factory)
    raw_body = json.dumps(
        inbound_payload(sender="15559999999", message_id="wamid.UNKNOWN1"),
        separators=(",", ":"),
    ).encode("utf-8")

    response = client.post(
        "/webhooks/whatsapp",
        content=raw_body,
        headers={
            "X-Hub-Signature-256": meta_signature(raw_body),
            "Content-Type": "application/json",
        },
    )

    assert response.status_code == 200
    assert response.json()["counts"]["unmatched"] == 1

    row = (
        await db_session.execute(
            text(
                "SELECT whatsapp_opt_in_at, service_window_expires_at "
                "FROM kemet_trusted_recipients WHERE id = :id"
            ),
            {"id": ids["recipient_id"]},
        )
    ).mappings().first()

    assert row["whatsapp_opt_in_at"] is None
    assert row["service_window_expires_at"] is None


def test_webhook_post_without_signature_is_refused(db_session_factory):
    client = webhook_client(db_session_factory)
    raw_body = json.dumps(inbound_payload(), separators=(",", ":")).encode("utf-8")

    response = client.post(
        "/webhooks/whatsapp",
        content=raw_body,
        headers={"Content-Type": "application/json"},
    )

    assert response.status_code == 401
