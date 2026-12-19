import asyncio
import hashlib
import threading
import hmac
import json
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker

from app.db import get_session
from app.adapters.errors import ProviderError
from app.outbox_repository import OutboxRepository
from app.outbox_worker import (
    DeliveryRejected,
    DeliveryUncertain,
    OutboxWorker,
)
from app.delivery_reconciliation import DeliveryReconciliation
from app.whatsapp_webhook import (
    replay_unmatched_whatsapp_events,
    router as whatsapp_webhook_router,
)


TEST_SECRET = "test-secret"


class FakeSecretResolver:
    async def resolve(self, credential_ref):
        return "fake-provider-credential"


class FakeAdapter:
    """
    Implements the worker's send_text/send_template contract.

    result:
      confirmed -> accepted=True and a provider message ID
      rejected  -> accepted=False
      uncertain -> raises DeliveryUncertain
    """

    def __init__(self, result="confirmed", provider_message_id=None):
        self.result = result
        self.provider_message_id = (
            provider_message_id or f"fake-{uuid.uuid4()}"
        )
        self.send_count = 0

    async def send_text(self, *, recipient_id, text):
        self.send_count += 1

        if self.result == "uncertain":
            raise DeliveryUncertain("Simulated uncertain send")

        if self.result == "rejected":
            return {
                "accepted": False,
                "provider_message_id": None,
            }

        return {
            "accepted": True,
            "provider_message_id": self.provider_message_id,
        }

    async def send_template(self, *, recipient_id, template):
        self.send_count += 1

        if self.result == "uncertain":
            raise DeliveryUncertain("Simulated uncertain send")

        if self.result == "rejected":
            return {
                "accepted": False,
                "provider_message_id": None,
            }

        return {
            "accepted": True,
            "provider_message_id": self.provider_message_id,
        }


class FakeStatusClient:
    def __init__(self, result=None):
        self.result = result
        self.calls = []

    async def get_message_status(self, *, provider_message_id):
        self.calls.append(provider_message_id)

        if isinstance(self.result, Exception):
            raise self.result

        return self.result


class FakeTelegramStatusClient:
    def __init__(self):
        self.calls = []

    async def get_message_status(self, *, provider_message_id):
        self.calls.append(provider_message_id)
        raise AssertionError(
            "Telegram status lookup must not be called."
        )


@pytest.fixture
def identities():
    return {
        "owner_id": uuid.uuid4(),
        "account_id": uuid.uuid4(),
        "recipient_id": uuid.uuid4(),
        "outbox_id": uuid.uuid4(),
    }


async def seed_connector(
    session,
    identities,
    *,
    provider="whatsapp",
    provider_recipient_id="15551234567",
    set_consent=True,
):
    owner_id = identities["owner_id"]
    account_id = identities["account_id"]
    recipient_id = identities["recipient_id"]

    await session.execute(
        text(
            """
            INSERT INTO kemet_users (id)
            VALUES (:owner_id)
            ON CONFLICT (id) DO NOTHING
            """
        ),
        {"owner_id": owner_id},
    )

    await session.execute(
        text(
            """
            INSERT INTO kemet_connector_accounts (
                id,
                owner_id,
                provider,
                external_account_id,
                display_name,
                credential_ref,
                status
            )
            VALUES (
                :id,
                :owner_id,
                :provider,
                :external_account_id,
                :display_name,
                :credential_ref,
                'active'
            )
            """
        ),
        {
            "id": account_id,
            "owner_id": owner_id,
            "provider": provider,
            "external_account_id": "test-phone-number-id",
            "display_name": "Integration test account",
            "credential_ref": "secret://integration-test",
        },
    )

    await session.execute(
        text(
            """
            INSERT INTO kemet_trusted_recipients (
                id,
                owner_id,
                connector_account_id,
                provider,
                provider_recipient_id,
                display_name,
                verified_at,
                whatsapp_opt_in_at,
                service_window_expires_at
            )
            VALUES (
                :id,
                :owner_id,
                :account_id,
                :provider,
                :provider_recipient_id,
                :display_name,
                now(),
                CASE WHEN :set_consent THEN now() ELSE NULL END,
                CASE WHEN :set_consent
                     THEN now() + interval '1 day'
                     ELSE NULL END
            )
            """
        ),
        {
            "id": recipient_id,
            "owner_id": owner_id,
            "account_id": account_id,
            "provider": provider,
            "provider_recipient_id": provider_recipient_id,
            "display_name": "Integration test recipient",
            "set_consent": set_consent,
        },
    )


    await session.commit()


async def create_approved_outbox(
    session,
    identities,
    *,
    provider="whatsapp",
    message_kind="text",
    payload=None,
):
    payload = payload or {"text": "Integration test message"}

    repository = OutboxRepository(session)

    record = await repository.create_draft(
        owner_id=identities["owner_id"],
        connector_account_id=identities["account_id"],
        recipient_id=identities["recipient_id"],
        provider=provider,
        message_kind=message_kind,
        payload=payload,
        idempotency_key=f"test-{uuid.uuid4()}",
    )

    outbox_id = (
        record["id"]
        if isinstance(record, dict)
        else record.id
    )

    digest = (
        record["payload_digest"]
        if isinstance(record, dict)
        else record.payload_digest
    )

    await repository.approve(
        owner_id=identities["owner_id"],
        outbox_id=outbox_id,
        expected_payload_digest=digest,
    )

    # The worker accepts approved/queued rows. Put the approved message
    # into the queue state explicitly for this integration scenario.
    await session.execute(
        text(
            """
            UPDATE kemet_connector_outbox
            SET status = 'queued',
                queued_at = now()
            WHERE id = :outbox_id
            """
        ),
        {"outbox_id": outbox_id},
    )
    await session.commit()

    return outbox_id


def build_worker(
    db_session_factory,
    adapter,
    *,
    worker_id="integration-worker",
    whatsapp_status_client=None,
    telegram_status_client=None,
):
    def adapter_factory(*, provider, credential):
        return adapter

    return OutboxWorker(
        db_session_factory,
        adapter_factory=adapter_factory,
        secret_resolver=FakeSecretResolver(),
        worker_id=worker_id,
        whatsapp_status_client=whatsapp_status_client,
        telegram_status_client=telegram_status_client,
    )


async def get_outbox_row(session, outbox_id):
    result = await session.execute(
        text(
            """
            SELECT *
            FROM kemet_connector_outbox
            WHERE id = :outbox_id
            """
        ),
        {"outbox_id": outbox_id},
    )
    return result.mappings().one()


async def get_last_delivery_event(session, outbox_id):
    result = await session.execute(
        text(
            """
            SELECT event_type, event_payload
            FROM kemet_delivery_events
            WHERE outbox_id = :outbox_id
            ORDER BY received_at DESC, id DESC
            LIMIT 1
            """
        ),
        {"outbox_id": outbox_id},
    )
    return result.mappings().first()


async def seed_uncertain_outbox(
    session,
    identities,
    *,
    provider_message_id="wa-message-uncertain",
):
    outbox_id = await create_approved_outbox(
        session,
        identities,
        provider="whatsapp",
    )

    await session.execute(
        text(
            """
            UPDATE kemet_connector_outbox
            SET status = 'uncertain',
                delivery_outcome = 'uncertain',
                provider_message_id = :provider_message_id,
                lease_owner = NULL,
                lease_until = NULL
            WHERE id = :outbox_id
            """
        ),
        {
            "outbox_id": outbox_id,
            "provider_message_id": provider_message_id,
        },
    )
    await session.commit()

    return outbox_id


@pytest.mark.asyncio
async def test_happy_path_sends_once_and_records_provider_id(
    db_session_factory,
    db_session,
    identities,
):
    await seed_connector(db_session, identities)

    outbox_id = await create_approved_outbox(
        db_session,
        identities,
    )

    adapter = FakeAdapter(
        result="confirmed",
        provider_message_id="wa-confirmed-001",
    )
    worker = build_worker(db_session_factory, adapter)

    worked = await worker.run_once()

    assert worked is True
    assert adapter.send_count == 1

    async with db_session_factory() as session:
        row = await get_outbox_row(session, outbox_id)

    assert row["provider_message_id"] == "wa-confirmed-001"
    # _record_result writes the same outcome into both columns.
    assert row["status"] == "sent"
    assert row["delivery_outcome"] == "sent"


@pytest.mark.asyncio
async def test_second_worker_attempt_does_nothing_after_sent(
    db_session_factory,
    db_session,
    identities,
):
    await seed_connector(db_session, identities)

    outbox_id = await create_approved_outbox(
        db_session,
        identities,
    )

    adapter = FakeAdapter(
        result="confirmed",
        provider_message_id="wa-confirmed-002",
    )

    first_worker = build_worker(
        db_session_factory,
        adapter,
        worker_id="worker-one",
    )
    second_worker = build_worker(
        db_session_factory,
        adapter,
        worker_id="worker-two",
    )

    assert await first_worker.run_once() is True
    assert await second_worker.run_once() is False
    assert adapter.send_count == 1

    async with db_session_factory() as session:
        row = await get_outbox_row(session, outbox_id)

    assert row["provider_message_id"] == "wa-confirmed-002"


@pytest.mark.asyncio
async def test_two_workers_racing_for_one_message_send_once(
    db_session_factory,
    db_session,
    identities,
):
    """
    Two workers run at the same time against one queued message. The claim has
    to let exactly one of them through: the other must find nothing to claim
    while the first is still inside the provider call.
    """
    await seed_connector(db_session, identities)

    outbox_id = await create_approved_outbox(db_session, identities)

    started = asyncio.Event()
    release = asyncio.Event()

    class BlockingAdapter(FakeAdapter):
        # Only the first send blocks, so a broken claim shows up as a second
        # send rather than as a hung test.
        blocked = False

        async def send_text(self, *, recipient_id, text):
            if not self.blocked:
                self.blocked = True
                started.set()
                await release.wait()
            return await super().send_text(
                recipient_id=recipient_id,
                text=text,
            )

    adapter = BlockingAdapter(
        result="confirmed",
        provider_message_id="wa-race-001",
    )

    first_worker = build_worker(
        db_session_factory,
        adapter,
        worker_id="racer-one",
    )
    second_worker = build_worker(
        db_session_factory,
        adapter,
        worker_id="racer-two",
    )

    first = asyncio.create_task(first_worker.run_once())
    await asyncio.wait_for(started.wait(), timeout=10)

    # The message is claimed and in flight right now.
    second = await asyncio.wait_for(second_worker.run_once(), timeout=10)
    assert second is False, "a second worker claimed an in-flight message"

    release.set()
    assert await asyncio.wait_for(first, timeout=10) is True
    assert adapter.send_count == 1

    async with db_session_factory() as session:
        row = await get_outbox_row(session, outbox_id)

    assert row["status"] == "sent"
    assert row["provider_message_id"] == "wa-race-001"


@pytest.mark.asyncio
async def test_expired_lease_is_not_reclaimed_or_resent(
    db_session_factory,
    db_session,
    identities,
):
    await seed_connector(db_session, identities)

    outbox_id = await create_approved_outbox(
        db_session,
        identities,
    )

    # Simulate a worker that claimed the row and died while sending: the row
    # is in the real mid-send state ('sending' with the claim stamped well in
    # the past), not already quarantined. An expired sending lease is not
    # proof that the provider did not accept the request, so the worker has to
    # recover it and quarantine it as uncertain rather than resend.
    await db_session.execute(
        text(
            """
            UPDATE kemet_connector_outbox
            SET status = 'sending',
                delivery_outcome = 'pending',
                claim_token = gen_random_uuid(),
                claimed_at = now() - interval '20 minutes',
                lease_owner = 'dead-worker',
                lease_until = now() - interval '10 minutes',
                sending_started_at = now() - interval '20 minutes'
            WHERE id = :outbox_id
            """
        ),
        {"outbox_id": outbox_id},
    )
    await db_session.commit()

    adapter = FakeAdapter(result="confirmed")
    worker = build_worker(
        db_session_factory,
        adapter,
        worker_id="replacement-worker",
    )

    worked = await worker.run_once()

    assert worked is False
    assert adapter.send_count == 0

    async with db_session_factory() as session:
        row = await get_outbox_row(session, outbox_id)
        event = await get_last_delivery_event(session, outbox_id)

    assert row["status"] == "uncertain"
    assert row["delivery_outcome"] == "uncertain"
    # Recovery is what moved it, not a pre-seeded value.
    assert row["last_delivery_error_code"] == "StaleSendingRecovery"
    assert row["claim_token"] is None
    assert event["event_type"] == "uncertain"
    assert "Sending lease expired" in str(event["event_payload"])


@pytest.mark.asyncio
async def test_whatsapp_delivered_status_reconciles_uncertain(
    db_session_factory,
    db_session,
    identities,
):
    await seed_connector(db_session, identities)

    outbox_id = await seed_uncertain_outbox(
        db_session,
        identities,
        provider_message_id="wa-delivered-001",
    )

    whatsapp_client = FakeStatusClient(
        {
            "status": "delivered",
            "provider_message_id": "wa-delivered-001",
        }
    )
    telegram_client = FakeTelegramStatusClient()

    async with db_session_factory() as session:
        reconciliation = DeliveryReconciliation(
            session,
            telegram_status_client=telegram_client,
            whatsapp_status_client=whatsapp_client,
        )
        result = await reconciliation.reconcile(outbox_id)
        # reconcile() is transaction-agnostic: the caller owns the commit.
        await session.commit()

    assert result["resend"] is False
    # _apply_confirmed maps the provider status straight onto both columns.
    assert result["result"] == "delivered"
    assert whatsapp_client.calls == ["wa-delivered-001"]
    assert telegram_client.calls == []

    async with db_session_factory() as session:
        row = await get_outbox_row(session, outbox_id)

    assert row["provider_message_id"] == "wa-delivered-001"
    assert row["status"] == "delivered"
    assert row["delivery_outcome"] == "delivered"


@pytest.mark.asyncio
async def test_whatsapp_failed_status_is_recorded_without_resend(
    db_session_factory,
    db_session,
    identities,
):
    await seed_connector(db_session, identities)

    outbox_id = await seed_uncertain_outbox(
        db_session,
        identities,
        provider_message_id="wa-failed-001",
    )

    whatsapp_client = FakeStatusClient(
        {
            "status": "failed",
            "provider_message_id": "wa-failed-001",
        }
    )
    telegram_client = FakeTelegramStatusClient()

    async with db_session_factory() as session:
        reconciliation = DeliveryReconciliation(
            session,
            telegram_status_client=telegram_client,
            whatsapp_status_client=whatsapp_client,
        )
        result = await reconciliation.reconcile(outbox_id)
        # reconcile() is transaction-agnostic: the caller owns the commit.
        await session.commit()

    assert result["resend"] is False
    assert result["result"] == "failed"
    assert whatsapp_client.calls == ["wa-failed-001"]

    async with db_session_factory() as session:
        row = await get_outbox_row(session, outbox_id)

    assert row["status"] == "failed"
    assert row["delivery_outcome"] == "failed"
    assert telegram_client.calls == []

    async with db_session_factory() as session:
        row = await get_outbox_row(session, outbox_id)

    assert row["delivery_outcome"] == "failed"


def meta_status_payload(
    *,
    provider_message_id,
    status,
    timestamp="1760000000",
):
    return {
        "object": "whatsapp_business_account",
        "entry": [
            {
                "id": "test-business-account",
                "changes": [
                    {
                        "field": "messages",
                        "value": {
                            "messaging_product": "whatsapp",
                            "metadata": {
                                "display_phone_number": "15550000000",
                                "phone_number_id": "test-phone-number-id",
                            },
                            "statuses": [
                                {
                                    "id": provider_message_id,
                                    "status": status,
                                    "timestamp": timestamp,
                                    "recipient_id": "15551234567",
                                }
                            ],
                        },
                    }
                ],
            }
        ],
    }


def meta_signature(body: bytes) -> str:
    digest = hmac.new(
        TEST_SECRET.encode("utf-8"),
        body,
        hashlib.sha256,
    ).hexdigest()
    return f"sha256={digest}"


def make_webhook_client(db_session_factory):
    app = FastAPI()
    app.state.session_factory = db_session_factory
    app.state.settings = SimpleNamespace(
        meta_app_secret=TEST_SECRET
    )
    app.include_router(whatsapp_webhook_router)
    return TestClient(app)


@pytest.mark.asyncio
async def test_duplicate_whatsapp_webhook_event_is_deduplicated(
    db_session,
    db_session_factory,
    identities,
):
    await seed_connector(db_session, identities)

    outbox_id = await seed_uncertain_outbox(
        db_session,
        identities,
        provider_message_id="wa-duplicate-001",
    )

    payload = meta_status_payload(
        provider_message_id="wa-duplicate-001",
        status="delivered",
    )
    raw_body = json.dumps(
        payload,
        separators=(",", ":"),
    ).encode("utf-8")

    client = make_webhook_client(db_session_factory)
    headers = {
        "X-Hub-Signature-256": meta_signature(raw_body),
        "Content-Type": "application/json",
    }

    first = client.post(
        "/webhooks/whatsapp",
        content=raw_body,
        headers=headers,
    )
    second = client.post(
        "/webhooks/whatsapp",
        content=raw_body,
        headers=headers,
    )

    assert first.status_code == 200
    assert second.status_code == 200

    async with db_session_factory() as session:
        webhook_count = await session.execute(
            text(
                """
                SELECT count(*)
                FROM kemet_connector_webhook_events
                WHERE connector_account_id = :account_id
                """
            ),
            {"account_id": identities["account_id"]},
        )
        event_count = await session.execute(
            text(
                """
                SELECT count(*)
                FROM kemet_delivery_events
                WHERE outbox_id = :outbox_id
                """
            ),
            {"outbox_id": outbox_id},
        )

    assert webhook_count.scalar_one() == 1
    assert event_count.scalar_one() == 1


@pytest.mark.asyncio
async def test_concurrent_duplicate_webhook_deliveries_store_one_event(
    db_session,
    db_session_factory,
    identities,
):
    """
    The same signed delivery arriving twice at the same moment. Both requests
    can pass the "have I seen this?" check before either inserts, so the
    database constraint is what has to hold: exactly one webhook event and one
    delivery event may be stored.
    """
    await seed_connector(db_session, identities)

    outbox_id = await seed_uncertain_outbox(
        db_session,
        identities,
        provider_message_id="wa-concurrent-001",
    )

    payload = meta_status_payload(
        provider_message_id="wa-concurrent-001",
        status="delivered",
    )
    raw_body = json.dumps(
        payload,
        separators=(",", ":"),
    ).encode("utf-8")
    headers = {
        "X-Hub-Signature-256": meta_signature(raw_body),
        "Content-Type": "application/json",
    }

    barrier = threading.Barrier(2)

    def deliver():
        client = make_webhook_client(db_session_factory)
        barrier.wait(timeout=10)
        return client.post(
            "/webhooks/whatsapp",
            content=raw_body,
            headers=headers,
        )

    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = [pool.submit(deliver) for _ in range(2)]
        responses = [future.result(timeout=30) for future in futures]

    for response in responses:
        assert response.status_code == 200

    async with db_session_factory() as session:
        webhook_count = await session.execute(
            text(
                """
                SELECT count(*)
                FROM kemet_connector_webhook_events
                WHERE connector_account_id = :account_id
                """
            ),
            {"account_id": identities["account_id"]},
        )
        event_count = await session.execute(
            text(
                """
                SELECT count(*)
                FROM kemet_delivery_events
                WHERE outbox_id = :outbox_id
                """
            ),
            {"outbox_id": outbox_id},
        )

    assert webhook_count.scalar_one() == 1
    assert event_count.scalar_one() == 1


@pytest.mark.asyncio
async def test_invalid_whatsapp_signature_returns_401_and_writes_nothing(
    db_session,
    db_session_factory,
    identities,
):
    await seed_connector(db_session, identities)

    outbox_id = await seed_uncertain_outbox(
        db_session,
        identities,
        provider_message_id="wa-invalid-signature-001",
    )

    async with db_session_factory() as session:
        before_webhooks = await session.execute(
            text("SELECT count(*) FROM kemet_connector_webhook_events")
        )
        before_delivery_events = await session.execute(
            text("SELECT count(*) FROM kemet_delivery_events")
        )
        before_row = await get_outbox_row(session, outbox_id)

    before_webhooks_count = before_webhooks.scalar_one()
    before_delivery_events_count = before_delivery_events.scalar_one()

    payload = meta_status_payload(
        provider_message_id="wa-invalid-signature-001",
        status="delivered",
    )
    raw_body = json.dumps(
        payload,
        separators=(",", ":"),
    ).encode("utf-8")

    client = make_webhook_client(db_session_factory)
    response = client.post(
        "/webhooks/whatsapp",
        content=raw_body,
        headers={
            "X-Hub-Signature-256": "sha256=" + ("0" * 64),
            "Content-Type": "application/json",
        },
    )

    assert response.status_code == 401

    async with db_session_factory() as session:
        after_webhooks = await session.execute(
            text("SELECT count(*) FROM kemet_connector_webhook_events")
        )
        after_delivery_events = await session.execute(
            text("SELECT count(*) FROM kemet_delivery_events")
        )
        after_row = await get_outbox_row(session, outbox_id)

    assert after_webhooks.scalar_one() == before_webhooks_count
    assert after_delivery_events.scalar_one() == before_delivery_events_count

    # A rejected webhook must leave the message itself untouched, not just
    # avoid inserting rows: nothing may settle or reopen it on a bad signature.
    for field in (
        "status",
        "delivery_outcome",
        "provider_message_id",
        "last_delivery_error_code",
        "updated_at",
    ):
        assert after_row[field] == before_row[field], field

@pytest.mark.asyncio
async def test_status_arriving_before_provider_id_is_replayed(
    db_session,
    db_session_factory,
    identities,
):
    """
    WhatsApp can report a status before we have stored that message's provider
    ID. The event cannot be matched then, and it used to be marked as seen and
    never looked at again. It now stays retryable and a replay settles it.
    """
    await seed_connector(db_session, identities)

    outbox_id = await seed_uncertain_outbox(
        db_session,
        identities,
        provider_message_id="wa-late-001",
    )
    # The provider ID is not known yet on our side.
    await db_session.execute(
        text(
            """
            UPDATE kemet_connector_outbox
            SET provider_message_id = NULL
            WHERE id = :outbox_id
            """
        ),
        {"outbox_id": outbox_id},
    )
    await db_session.commit()

    payload = meta_status_payload(
        provider_message_id="wa-late-001",
        status="delivered",
    )
    raw_body = json.dumps(
        payload,
        separators=(",", ":"),
    ).encode("utf-8")

    client = make_webhook_client(db_session_factory)
    response = client.post(
        "/webhooks/whatsapp",
        content=raw_body,
        headers={
            "X-Hub-Signature-256": meta_signature(raw_body),
            "Content-Type": "application/json",
        },
    )
    assert response.status_code == 200

    async with db_session_factory() as session:
        unmatched_events = await session.execute(
            text(
                """
                SELECT count(*)
                FROM kemet_delivery_events
                WHERE outbox_id = :outbox_id
                """
            ),
            {"outbox_id": outbox_id},
        )
    assert unmatched_events.scalar_one() == 0

    # Now the provider ID is stored, so the stored event can be matched.
    await db_session.execute(
        text(
            """
            UPDATE kemet_connector_outbox
            SET provider_message_id = 'wa-late-001'
            WHERE id = :outbox_id
            """
        ),
        {"outbox_id": outbox_id},
    )
    await db_session.commit()

    async with db_session_factory() as session:
        replayed = await replay_unmatched_whatsapp_events(session)
        await session.commit()

    assert replayed == 1

    async with db_session_factory() as session:
        row = await get_outbox_row(session, outbox_id)
        event_count = await session.execute(
            text(
                """
                SELECT count(*)
                FROM kemet_delivery_events
                WHERE outbox_id = :outbox_id
                """
            ),
            {"outbox_id": outbox_id},
        )
        # A second replay must not create a second delivery event.
        await replay_unmatched_whatsapp_events(session)
        await session.commit()

    assert event_count.scalar_one() == 1
    assert row["status"] == "delivered"
    assert row["delivery_outcome"] == "delivered"


@pytest.mark.asyncio
async def test_worker_tick_replays_unmatched_status_without_a_manual_call(
    db_session,
    db_session_factory,
    identities,
):
    """
    The same early-status case, but nothing calls the replay by hand: the
    worker tick has to do it, otherwise the stored event is never used.
    """
    await seed_connector(db_session, identities)

    outbox_id = await seed_uncertain_outbox(
        db_session,
        identities,
        provider_message_id="wa-late-002",
    )
    await db_session.execute(
        text(
            """
            UPDATE kemet_connector_outbox
            SET provider_message_id = NULL
            WHERE id = :outbox_id
            """
        ),
        {"outbox_id": outbox_id},
    )
    await db_session.commit()

    payload = meta_status_payload(
        provider_message_id="wa-late-002",
        status="delivered",
    )
    raw_body = json.dumps(
        payload,
        separators=(",", ":"),
    ).encode("utf-8")

    client = make_webhook_client(db_session_factory)
    response = client.post(
        "/webhooks/whatsapp",
        content=raw_body,
        headers={
            "X-Hub-Signature-256": meta_signature(raw_body),
            "Content-Type": "application/json",
        },
    )
    assert response.status_code == 200

    await db_session.execute(
        text(
            """
            UPDATE kemet_connector_outbox
            SET provider_message_id = 'wa-late-002'
            WHERE id = :outbox_id
            """
        ),
        {"outbox_id": outbox_id},
    )
    await db_session.commit()

    # No manual replay: just a worker tick. There is nothing to send here, so
    # run_once returns False, but the tick still has to settle the status.
    worker = build_worker(
        db_session_factory,
        FakeAdapter(result="confirmed"),
    )
    assert await worker.run_once() is False

    async with db_session_factory() as session:
        row = await get_outbox_row(session, outbox_id)

    assert row["status"] == "delivered"
    assert row["delivery_outcome"] == "delivered"


@pytest.mark.asyncio
async def test_worker_tick_settles_uncertain_message_from_provider_status(
    db_session,
    db_session_factory,
    identities,
):
    """
    An uncertain message that the provider can already answer about is
    settled by a plain worker tick. Nothing in the app called the
    reconciliation path before this.
    """
    await seed_connector(db_session, identities)

    outbox_id = await seed_uncertain_outbox(
        db_session,
        identities,
        provider_message_id="wa-idle-001",
    )
    await db_session.execute(
        text(
            """
            UPDATE kemet_connector_outbox
            SET outcome_recorded_at = now() - interval '5 minutes'
            WHERE id = :outbox_id
            """
        ),
        {"outbox_id": outbox_id},
    )
    await db_session.commit()

    status_client = FakeStatusClient(
        {
            "status": "delivered",
            "provider_message_id": "wa-idle-001",
        }
    )
    worker = build_worker(
        db_session_factory,
        FakeAdapter(result="confirmed"),
        whatsapp_status_client=status_client,
    )

    # Nothing to send, so the tick reports False, but it still has to settle.
    assert await worker.run_once() is False
    assert status_client.calls == ["wa-idle-001"]

    async with db_session_factory() as session:
        row = await get_outbox_row(session, outbox_id)

    assert row["status"] == "delivered"
    assert row["delivery_outcome"] == "delivered"


@pytest.mark.asyncio
async def test_late_sent_status_does_not_downgrade_delivered(
    db_session,
    db_session_factory,
    identities,
):
    """
    Provider notifications can arrive out of order. A "sent" that shows up
    after a "delivered" must not move the message backwards; the event is
    still stored, it just does not win.
    """
    await seed_connector(db_session, identities)

    outbox_id = await seed_uncertain_outbox(
        db_session,
        identities,
        provider_message_id="wa-order-001",
    )

    client = make_webhook_client(db_session_factory)

    def deliver(status: str, timestamp: str):
        payload = meta_status_payload(
            provider_message_id="wa-order-001",
            status=status,
            timestamp=timestamp,
        )
        raw_body = json.dumps(
            payload,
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

    deliver("delivered", "1700000200")
    deliver("sent", "1700000100")

    async with db_session_factory() as session:
        row = await get_outbox_row(session, outbox_id)
        event_types = await session.execute(
            text(
                """
                SELECT event_type, count(*)
                FROM kemet_delivery_events
                WHERE outbox_id = :outbox_id
                GROUP BY event_type
                ORDER BY event_type
                """
            ),
            {"outbox_id": outbox_id},
        )

    assert row["status"] == "delivered"
    assert row["delivery_outcome"] == "delivered"
    # Both provider events were kept for the record.
    assert [(r[0], r[1]) for r in event_types] == [
        ("delivered", 1),
        ("sent", 1),
    ]


@pytest.mark.asyncio
async def test_late_failed_status_does_not_undo_delivered(
    db_session,
    db_session_factory,
    identities,
):
    """
    A "failed" arriving after a confirmed "delivered" is weaker evidence, not
    newer truth. It is kept in the event log but must not undo the delivery.
    """
    await seed_connector(db_session, identities)

    outbox_id = await seed_uncertain_outbox(
        db_session,
        identities,
        provider_message_id="wa-order-002",
    )

    client = make_webhook_client(db_session_factory)

    def deliver(status: str, timestamp: str):
        payload = meta_status_payload(
            provider_message_id="wa-order-002",
            status=status,
            timestamp=timestamp,
        )
        raw_body = json.dumps(
            payload,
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

    deliver("delivered", "1700000300")
    deliver("failed", "1700000400")

    async with db_session_factory() as session:
        row = await get_outbox_row(session, outbox_id)
        event_types = await session.execute(
            text(
                """
                SELECT event_type, count(*)
                FROM kemet_delivery_events
                WHERE outbox_id = :outbox_id
                GROUP BY event_type
                ORDER BY event_type
                """
            ),
            {"outbox_id": outbox_id},
        )

    assert row["status"] == "delivered"
    assert row["delivery_outcome"] == "delivered"
    assert [(r[0], r[1]) for r in event_types] == [
        ("delivered", 1),
        ("failed", 1),
    ]


@pytest.mark.asyncio
async def test_confirmation_after_failure_goes_to_manual_review(
    db_session,
    db_session_factory,
    identities,
):
    """
    "failed" then "delivered" for the same message is contradictory evidence.
    Neither side may win automatically: the row is flagged for a person.
    """
    await seed_connector(db_session, identities)

    outbox_id = await seed_uncertain_outbox(
        db_session,
        identities,
        provider_message_id="wa-contra-001",
    )

    client = make_webhook_client(db_session_factory)

    def deliver(status: str, timestamp: str):
        payload = meta_status_payload(
            provider_message_id="wa-contra-001",
            status=status,
            timestamp=timestamp,
        )
        raw_body = json.dumps(
            payload,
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

    deliver("failed", "1700000500")
    deliver("delivered", "1700000600")

    async with db_session_factory() as session:
        row = await get_outbox_row(session, outbox_id)
        event_types = await session.execute(
            text(
                """
                SELECT event_type, count(*)
                FROM kemet_delivery_events
                WHERE outbox_id = :outbox_id
                GROUP BY event_type
                ORDER BY event_type
                """
            ),
            {"outbox_id": outbox_id},
        )

    assert row["status"] == "manual_review"
    assert row["delivery_outcome"] == "manual_review"
    assert row["last_delivery_error_code"] == "ContradictoryDeliveryEvidence"
    assert [(r[0], r[1]) for r in event_types] == [
        ("delivered", 1),
        ("failed", 1),
    ]


@pytest.mark.asyncio
async def test_delivery_event_uses_the_provider_timestamp(
    db_session,
    db_session_factory,
    identities,
):
    """
    The event time is when the provider says the status happened, not when we
    happened to receive the notification. Receipt time stays in created_at.
    """
    await seed_connector(db_session, identities)

    outbox_id = await seed_uncertain_outbox(
        db_session,
        identities,
        provider_message_id="wa-ts-001",
    )

    payload = meta_status_payload(
        provider_message_id="wa-ts-001",
        status="delivered",
        timestamp="1700000200",
    )
    raw_body = json.dumps(
        payload,
        separators=(",", ":"),
    ).encode("utf-8")

    client = make_webhook_client(db_session_factory)
    response = client.post(
        "/webhooks/whatsapp",
        content=raw_body,
        headers={
            "X-Hub-Signature-256": meta_signature(raw_body),
            "Content-Type": "application/json",
        },
    )
    assert response.status_code == 200

    async with db_session_factory() as session:
        occurred_at = await session.execute(
            text(
                """
                SELECT occurred_at, created_at
                FROM kemet_delivery_events
                WHERE outbox_id = :outbox_id
                  AND event_type = 'delivered'
                """
            ),
            {"outbox_id": outbox_id},
        )
        row = occurred_at.mappings().one()

    expected = datetime.fromtimestamp(1700000200, tz=timezone.utc)
    assert row["occurred_at"] == expected
    # Receipt time is still ours, and later than the provider's event time.
    assert row["created_at"] > row["occurred_at"]


@pytest.mark.asyncio
async def test_replayed_event_keeps_the_provider_timestamp(
    db_session,
    db_session_factory,
    identities,
):
    """
    An unmatched status is replayed later. The delivery record it creates must
    carry the time the provider reported, not the time of the replay.
    """
    await seed_connector(db_session, identities)

    outbox_id = await seed_uncertain_outbox(
        db_session,
        identities,
        provider_message_id="wa-late-003",
    )
    await db_session.execute(
        text(
            """
            UPDATE kemet_connector_outbox
            SET provider_message_id = NULL
            WHERE id = :outbox_id
            """
        ),
        {"outbox_id": outbox_id},
    )
    await db_session.commit()

    payload = meta_status_payload(
        provider_message_id="wa-late-003",
        status="delivered",
        timestamp="1700000700",
    )
    raw_body = json.dumps(
        payload,
        separators=(",", ":"),
    ).encode("utf-8")

    client = make_webhook_client(db_session_factory)
    response = client.post(
        "/webhooks/whatsapp",
        content=raw_body,
        headers={
            "X-Hub-Signature-256": meta_signature(raw_body),
            "Content-Type": "application/json",
        },
    )
    assert response.status_code == 200

    await db_session.execute(
        text(
            """
            UPDATE kemet_connector_outbox
            SET provider_message_id = 'wa-late-003'
            WHERE id = :outbox_id
            """
        ),
        {"outbox_id": outbox_id},
    )
    await db_session.commit()

    async with db_session_factory() as session:
        replayed = await replay_unmatched_whatsapp_events(session)
        await session.commit()

    assert replayed == 1

    async with db_session_factory() as session:
        event = await session.execute(
            text(
                """
                SELECT occurred_at
                FROM kemet_delivery_events
                WHERE outbox_id = :outbox_id
                  AND event_type = 'delivered'
                """
            ),
            {"outbox_id": outbox_id},
        )

    assert event.scalar_one() == datetime.fromtimestamp(
        1700000700,
        tz=timezone.utc,
    )


@pytest.mark.asyncio
async def test_two_notifications_of_the_same_status_stay_two_records(
    db_session,
    db_session_factory,
    identities,
):
    """
    The provider can send the same status twice with different times. Those are
    two provider events and the audit log has to keep both, not collapse them
    into one because the status word matches.
    """
    await seed_connector(db_session, identities)

    outbox_id = await seed_uncertain_outbox(
        db_session,
        identities,
        provider_message_id="wa-dupstatus-001",
    )

    client = make_webhook_client(db_session_factory)

    def deliver(timestamp: str):
        payload = meta_status_payload(
            provider_message_id="wa-dupstatus-001",
            status="delivered",
            timestamp=timestamp,
        )
        raw_body = json.dumps(
            payload,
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

    deliver("1700000800")
    deliver("1700000900")

    async with db_session_factory() as session:
        row = await get_outbox_row(session, outbox_id)
        events = await session.execute(
            text(
                """
                SELECT occurred_at
                FROM kemet_delivery_events
                WHERE outbox_id = :outbox_id
                  AND event_type = 'delivered'
                ORDER BY occurred_at
                """
            ),
            {"outbox_id": outbox_id},
        )

    assert row["status"] == "delivered"
    assert [r[0] for r in events] == [
        datetime.fromtimestamp(1700000800, tz=timezone.utc),
        datetime.fromtimestamp(1700000900, tz=timezone.utc),
    ]


@pytest.mark.asyncio
async def test_whatsapp_send_without_opt_in_is_rejected(
    db_session_factory,
    db_session,
    identities,
):
    await seed_connector(db_session, identities, set_consent=False)

    outbox_id = await create_approved_outbox(db_session, identities)

    adapter = FakeAdapter(result="confirmed", provider_message_id="wa-x")
    worker = build_worker(db_session_factory, adapter)

    worked = await worker.run_once()

    assert adapter.send_count == 0
    # The row was claimable, so the worker had to pick it up and refuse it.
    # "in (True, False)" asserted nothing at all.
    assert worked is True

    async with db_session_factory() as session:
        row = await get_outbox_row(session, outbox_id)

    assert row["status"] == "failed"
    assert row["delivery_outcome"] == "failed"
    assert row["last_delivery_error_code"] == "DeliveryRejected"

    async with db_session_factory() as session:
        event = await get_last_delivery_event(session, outbox_id)

    assert event["event_type"] == "failed"
    assert "no recorded WhatsApp opt-in" in str(event["event_payload"])


@pytest.mark.asyncio
async def test_whatsapp_send_after_opt_out_is_rejected(
    db_session_factory,
    db_session,
    identities,
):
    await seed_connector(db_session, identities)
    await db_session.execute(
        text(
            """
            -- A real opt-out: consent was recorded first, then withdrawn.
            -- No future-dated timestamp, so nothing can pass by treating a
            -- future opt-out as "already opted out".
            UPDATE kemet_trusted_recipients
            SET whatsapp_opt_in_at = now() - interval '10 minutes',
                whatsapp_opt_out_at = now() - interval '5 minutes'
            WHERE id = :recipient_id
            """
        ),
        {"recipient_id": identities["recipient_id"]},
    )
    await db_session.commit()

    outbox_id = await create_approved_outbox(db_session, identities)

    adapter = FakeAdapter(result="confirmed", provider_message_id="wa-y")
    worker = build_worker(db_session_factory, adapter)

    worked = await worker.run_once()

    # The row is queued and claimable, so the worker must have picked it up and
    # refused it. A run that claimed nothing would pass every other assertion
    # here without ever reaching the opt-out guard.
    assert worked is True
    assert adapter.send_count == 0

    async with db_session_factory() as session:
        row = await get_outbox_row(session, outbox_id)
        event = await get_last_delivery_event(session, outbox_id)

    assert row["status"] == "failed"
    assert row["delivery_outcome"] == "failed"
    assert row["last_delivery_error_code"] == "DeliveryRejected"
    assert event["event_type"] == "failed"
    assert "withdrew WhatsApp consent" in str(event["event_payload"])


@pytest.mark.asyncio
async def test_send_to_unverified_recipient_is_rejected(
    db_session_factory,
    db_session,
    identities,
):
    """
    Verification is the owner confirming the address belongs to the person
    they mean to reach. The recipient registry refuses to send to an
    unverified recipient, and the worker path must enforce the same rule
    rather than sending to whatever address was typed in.
    """
    await seed_connector(db_session, identities)
    await db_session.execute(
        text(
            """
            UPDATE kemet_trusted_recipients
            SET verified_at = NULL
            WHERE id = :recipient_id
            """
        ),
        {"recipient_id": identities["recipient_id"]},
    )
    await db_session.commit()

    outbox_id = await create_approved_outbox(db_session, identities)

    adapter = FakeAdapter(result="confirmed", provider_message_id="wa-z")
    worker = build_worker(db_session_factory, adapter)

    worked = await worker.run_once()

    # Same as the opt-out case: the row must actually have been claimed.
    assert worked is True
    assert adapter.send_count == 0

    async with db_session_factory() as session:
        row = await get_outbox_row(session, outbox_id)

    assert row["status"] == "failed"
    assert row["delivery_outcome"] == "failed"
    assert row["last_delivery_error_code"] == "DeliveryRejected"

    async with db_session_factory() as session:
        event = await get_last_delivery_event(session, outbox_id)

    assert event["event_type"] == "failed"
    assert "has not been verified" in str(event["event_payload"])


@pytest.mark.asyncio
async def test_provider_id_mismatch_persists_manual_review(
    db_session_factory,
    db_session,
    identities,
):
    """
    The provider answers about a different message than the one stored. That
    is not evidence about our message, so the row has to end up in manual
    review in the database rather than being settled from the answer.
    """
    await seed_connector(db_session, identities)

    outbox_id = await seed_uncertain_outbox(
        db_session,
        identities,
        provider_message_id="wa-mismatch-001",
    )

    async with db_session_factory() as session:
        reconciliation = DeliveryReconciliation(
            session,
            telegram_status_client=FakeTelegramStatusClient(),
            whatsapp_status_client=FakeStatusClient(
                {
                    "status": "failed",
                    "provider_message_id": "wa-someone-else-999",
                }
            ),
        )
        first = await reconciliation.reconcile(outbox_id)
        await session.commit()

    assert first["result"] == "manual_review"
    assert first["resend"] is False

    async with db_session_factory() as session:
        row = await get_outbox_row(session, outbox_id)

    assert row["status"] == "manual_review"
    assert row["delivery_outcome"] == "manual_review"


@pytest.mark.asyncio
async def test_provider_reply_without_message_id_persists_manual_review(
    db_session_factory,
    db_session,
    identities,
):
    """
    A status answer that does not say which message it is about proves nothing
    about ours. It must not settle the row; it goes to manual review.
    """
    await seed_connector(db_session, identities)

    outbox_id = await seed_uncertain_outbox(
        db_session,
        identities,
        provider_message_id="wa-noid-001",
    )

    async with db_session_factory() as session:
        reconciliation = DeliveryReconciliation(
            session,
            telegram_status_client=FakeTelegramStatusClient(),
            whatsapp_status_client=FakeStatusClient({"status": "delivered"}),
        )
        first = await reconciliation.reconcile(outbox_id)
        await session.commit()

    assert first["result"] == "manual_review"
    assert first["resend"] is False

    async with db_session_factory() as session:
        row = await get_outbox_row(session, outbox_id)

    assert row["status"] == "manual_review"
    assert row["delivery_outcome"] == "manual_review"
    # Not settled from the answer, even though the answer said "delivered".
    assert row["delivery_outcome"] != "delivered"


@pytest.mark.asyncio
async def test_conflicting_evidence_persists_manual_review(
    db_session_factory,
    db_session,
    identities,
):
    """
    Recorded evidence that says both "sent" and "failed" cannot be settled
    automatically. The message has to end up in manual review in the
    database, not just return that word to the caller.
    """
    await seed_connector(db_session, identities)

    outbox_id = await seed_uncertain_outbox(
        db_session,
        identities,
        provider_message_id="wa-conflict-001",
    )

    repository = OutboxRepository(db_session)

    # Separate transactions so the two events carry different timestamps:
    # "sent" came first, then "failed", which is the contradiction.
    await repository.record_event(
        outbox_id=outbox_id,
        provider="whatsapp",
        event_type="sent",
        provider_message_id="wa-conflict-001",
        event_payload={"source": "provider"},
    )
    await db_session.commit()

    await repository.record_event(
        outbox_id=outbox_id,
        provider="whatsapp",
        event_type="failed",
        # Same provider message as the "sent" event: the only thing that
        # contradicts is the status, not the identity.
        provider_message_id="wa-conflict-001",
        event_payload={"source": "provider"},
    )
    await db_session.commit()

    async with db_session_factory() as session:
        reconciliation = DeliveryReconciliation(
            session,
            telegram_status_client=FakeTelegramStatusClient(),
            # The stored evidence says the message was sent; the provider
            # now says it failed. That contradiction must not be settled
            # automatically.
            whatsapp_status_client=FakeStatusClient(
                {
                    "status": "failed",
                    "provider_message_id": "wa-conflict-001",
                }
            ),
        )
        first = await reconciliation.reconcile(outbox_id)
        await session.commit()

    assert first["result"] == "manual_review"
    assert first["resend"] is False

    async with db_session_factory() as session:
        row = await get_outbox_row(session, outbox_id)

    assert row["status"] == "manual_review"
    assert row["delivery_outcome"] == "manual_review"


@pytest.mark.asyncio
async def test_end_to_end_queue_send_and_webhook_delivery(
    db_session,
    db_session_factory,
    identities,
):
    """
    The whole loop in one run, through the app's own entry points only:
    a message is queued and approved, a worker tick sends it through a
    stand-in provider, the provider answers, and the delivery status comes
    back in through the webhook route. Nothing calls a helper by hand.
    """
    await seed_connector(db_session, identities)

    outbox_id = await create_approved_outbox(
        db_session,
        identities,
        payload={"text": "End to end message"},
    )

    adapter = FakeAdapter(
        result="confirmed",
        provider_message_id="wa-e2e-001",
    )
    worker = build_worker(db_session_factory, adapter)

    assert await worker.run_once() is True
    assert adapter.send_count == 1

    async with db_session_factory() as session:
        sent_row = await get_outbox_row(session, outbox_id)

    assert sent_row["status"] == "sent"
    assert sent_row["provider_message_id"] == "wa-e2e-001"

    # The provider now reports the message as delivered, through the route.
    payload = meta_status_payload(
        provider_message_id="wa-e2e-001",
        status="delivered",
    )
    raw_body = json.dumps(
        payload,
        separators=(",", ":"),
    ).encode("utf-8")

    client = make_webhook_client(db_session_factory)
    response = client.post(
        "/webhooks/whatsapp",
        content=raw_body,
        headers={
            "X-Hub-Signature-256": meta_signature(raw_body),
            "Content-Type": "application/json",
        },
    )
    assert response.status_code == 200

    async with db_session_factory() as session:
        final_row = await get_outbox_row(session, outbox_id)
        event_types = await session.execute(
            text(
                """
                SELECT event_type, count(*)
                FROM kemet_delivery_events
                WHERE outbox_id = :outbox_id
                GROUP BY event_type
                ORDER BY event_type
                """
            ),
            {"outbox_id": outbox_id},
        )
        webhook_state = await session.execute(
            text(
                """
                SELECT processing_status
                FROM kemet_connector_webhook_events
                WHERE connector_account_id = :account_id
                """
            ),
            {"account_id": identities["account_id"]},
        )

    assert final_row["status"] == "delivered"
    assert final_row["delivery_outcome"] == "delivered"
    assert final_row["provider_message_id"] == "wa-e2e-001"
    assert [(row[0], row[1]) for row in event_types] == [
        ("delivered", 1),
        ("sent", 1),
    ]
    assert webhook_state.scalar_one() == "processed"

    # One more tick must not resend a settled message.
    assert await worker.run_once() is False
    assert adapter.send_count == 1


class RateLimitedThenConfirmedAdapter(FakeAdapter):
    """The provider rate-limits the first attempt, then accepts."""

    def __init__(self, retry_after=None):
        super().__init__(
            result="confirmed",
            provider_message_id="wa-after-retry-001",
        )
        self.attempts = 0
        self.retry_after = retry_after

    async def send_text(self, *, recipient_id, text):
        self.attempts += 1
        if self.attempts == 1:
            raise ProviderError(
                "rate limited",
                status_code=429,
                retryable=True,
                retry_after=self.retry_after,
            )
        return {
            "accepted": True,
            "provider_message_id": self.provider_message_id,
        }


class PostAcceptanceFailureAdapter(FakeAdapter):
    """The provider may already have the message; the answer was lost.

    A 500, a transport error and an unreadable accepted body all land here.
    Resending any of them can deliver the same reply twice.
    """

    def __init__(self, status_code):
        super().__init__()
        self.attempts = 0
        self.status_code = status_code

    async def send_text(self, *, recipient_id, text):
        self.attempts += 1
        raise ProviderError(
            "outcome unknown",
            status_code=self.status_code,
            retryable=True,
        )


async def test_a_rate_limited_send_is_retried_once_before_giving_up(
    db_session_factory,
    db_session,
    identities,
):
    """A 503 is not a lost reply.

    The adapter marks this error retryable, which says the provider did not
    accept the message, so a second attempt cannot duplicate it. Before the
    retry, one transient 503 marked the row failed and the owner never
    learned his question went unanswered.
    """
    await seed_connector(db_session, identities)

    outbox_id = await create_approved_outbox(db_session, identities)

    adapter = RateLimitedThenConfirmedAdapter()
    worker = build_worker(db_session_factory, adapter)

    worked = await worker.run_once()

    assert worked is True
    assert adapter.attempts == 2

    async with db_session_factory() as session:
        row = await get_outbox_row(session, outbox_id)

    assert row["status"] == "sent"
    assert row["provider_message_id"] == "wa-after-retry-001"


@pytest.mark.parametrize("wait", [3600, 999999])
async def test_a_long_rate_limit_parks_the_row_instead_of_sleeping(
    db_session_factory,
    db_session,
    identities,
    monkeypatch,
    wait,
):
    """The loop is shared with every other reply, so it may not sleep an hour.

    A provider that asks for longer than the cap gets its row requeued with
    that wait recorded. Nothing was sent, so the row must not read as failed.
    """
    await seed_connector(db_session, identities)

    outbox_id = await create_approved_outbox(db_session, identities)

    adapter = RateLimitedThenConfirmedAdapter(retry_after=wait)
    worker = build_worker(db_session_factory, adapter)

    slept = []

    async def fake_sleep(seconds):
        slept.append(seconds)

    monkeypatch.setattr("app.outbox_worker.asyncio.sleep", fake_sleep)

    assert await worker.run_once() is True
    assert slept == []

    async with db_session_factory() as session:
        row = await get_outbox_row(session, outbox_id)
        failures = (
            await session.execute(
                text(
                    "SELECT count(*) FROM kemet_delivery_events"
                    " WHERE outbox_id = :outbox_id"
                    " AND event_type IN ('failed', 'uncertain')"
                ),
                {"outbox_id": outbox_id},
            )
        ).scalar_one()

    assert row["status"] == "queued"
    assert row["delivery_outcome"] == "pending"
    assert row["next_attempt_at"] is not None
    assert row["next_attempt_at"] > datetime.now(timezone.utc)
    assert str(wait) in (row["last_error"] or "")
    assert failures == 0

    # A parked row is not claimable until its wait is over.
    assert await worker.run_once() is False
    assert adapter.attempts == 1


async def test_a_short_rate_limit_is_still_waited_out(
    db_session_factory,
    db_session,
    identities,
    monkeypatch,
):
    """Under the cap the retry waits in place, as before."""
    await seed_connector(db_session, identities)

    outbox_id = await create_approved_outbox(db_session, identities)

    adapter = RateLimitedThenConfirmedAdapter(retry_after=5)
    worker = build_worker(db_session_factory, adapter)

    slept = []

    async def fake_sleep(seconds):
        slept.append(seconds)

    monkeypatch.setattr("app.outbox_worker.asyncio.sleep", fake_sleep)

    assert await worker.run_once() is True
    assert slept == [5]
    assert adapter.attempts == 2

    async with db_session_factory() as session:
        row = await get_outbox_row(session, outbox_id)

    assert row["status"] == "sent"


class AmbiguousFailureAdapter(FakeAdapter):
    """The request may have reached the provider; the answer never came back."""

    def __init__(self):
        super().__init__()
        self.attempts = 0

    async def send_text(self, *, recipient_id, text):
        self.attempts += 1
        raise ProviderError(
            "read timeout after the request was sent",
            retryable=False,
        )


async def test_an_ambiguous_failure_is_never_resent(
    db_session_factory,
    db_session,
    identities,
):
    """A duplicate reply is worse than a failure he can see.

    An error the adapter does not mark retryable may have been accepted, so
    it is recorded as uncertain and left for reconciliation, never resent.
    """
    await seed_connector(db_session, identities)

    outbox_id = await create_approved_outbox(db_session, identities)

    adapter = AmbiguousFailureAdapter()
    worker = build_worker(db_session_factory, adapter)

    await worker.run_once()

    assert adapter.attempts == 1

    async with db_session_factory() as session:
        row = await get_outbox_row(session, outbox_id)

    assert row["delivery_outcome"] != "sent"


async def test_the_delivery_counts_keep_a_rescued_retry_apart_from_a_failure(
    db_session_factory,
    db_session,
    identities,
):
    """A retried send is a first-send failure the retry saved.

    The count has to show both numbers, or the owner is told "no failures"
    on a day when the provider refused the first attempt of every reply.
    """
    from app.ops_api import delivery_counts

    await seed_connector(db_session, identities)

    outbox_id = await create_approved_outbox(db_session, identities)

    adapter = RateLimitedThenConfirmedAdapter()
    worker = build_worker(db_session_factory, adapter)

    await worker.run_once()

    async with db_session_factory() as session:
        row = await get_outbox_row(session, outbox_id)
        counts = await delivery_counts(
            session=session,
            user=SimpleNamespace(id=identities["owner_id"]),
        )

    assert row["status"] == "sent"
    assert adapter.attempts == 2

    last_day = counts["windows"]["last_day"]

    assert last_day["sent"] >= 1
    assert last_day["retried_then_sent"] >= 1
    assert last_day["first_send_failures"] >= 1
    assert last_day["from"] < last_day["to"]


async def test_a_server_error_after_the_request_is_never_resent(
    db_session_factory,
    db_session,
    identities,
):
    """A 500 may arrive after the provider already accepted the message.

    The adapter marks it retryable, but retryable is not the same as "nothing
    was sent". Resending it can deliver the same reply twice, which is worse
    than a failure he can see, so it ends uncertain and is never resent.
    """
    await seed_connector(db_session, identities)

    outbox_id = await create_approved_outbox(db_session, identities)

    adapter = PostAcceptanceFailureAdapter(status_code=503)
    worker = build_worker(db_session_factory, adapter)

    await worker.run_once()

    assert adapter.attempts == 1

    async with db_session_factory() as session:
        row = await get_outbox_row(session, outbox_id)

    assert row["delivery_outcome"] != "sent"


async def test_a_transport_error_is_never_resent(
    db_session_factory,
    db_session,
    identities,
):
    """A transport error means the request may have arrived. Never resent."""
    await seed_connector(db_session, identities)

    outbox_id = await create_approved_outbox(db_session, identities)

    adapter = PostAcceptanceFailureAdapter(status_code=None)
    worker = build_worker(db_session_factory, adapter)

    await worker.run_once()

    assert adapter.attempts == 1

    async with db_session_factory() as session:
        row = await get_outbox_row(session, outbox_id)

    assert row["delivery_outcome"] != "sent"


async def test_a_rate_limited_retry_waits_the_time_the_provider_asked_for(
    db_session_factory,
    db_session,
    identities,
    monkeypatch,
):
    """A retry aimed straight back at the same limit is a second refusal.

    The provider says how long to wait in Retry-After; the retry uses that
    instead of a fixed pause.
    """
    from app import outbox_worker as worker_module

    waited: list[float] = []

    async def fake_sleep(seconds):
        waited.append(seconds)

    monkeypatch.setattr(worker_module.asyncio, "sleep", fake_sleep)

    await seed_connector(db_session, identities)

    await create_approved_outbox(db_session, identities)

    adapter = RateLimitedThenConfirmedAdapter(retry_after=2.0)
    worker = build_worker(db_session_factory, adapter)

    await worker.run_once()

    assert adapter.attempts == 2
    assert waited == [2.0]


# ---------------------------------------------------------------------
# The delivery counter: the owner's numbers, and only his
# ---------------------------------------------------------------------


def test_the_delivery_route_depends_on_the_signed_in_owner():
    """The counter is not public: the route declares the auth dependency.

    Checking the dependency is what proves the route is gated; a test client
    call would only prove what the override was told to do.
    """
    from app import ops_api
    from app.security import get_current_user

    route = next(
        route
        for route in ops_api.router.routes
        if getattr(route, "path", None) == "/ops/delivery"
    )

    assert any(
        dependency.call is get_current_user
        for dependency in route.dependant.dependencies
    )


async def _delivery_event(
    session, owner_id, account_id, event_type="sent", retried=False, provider="telegram"
):
    await session.execute(
        text(
            """
            INSERT INTO kemet_delivery_events
                (connector_account_id, owner_id, provider, source_event_id,
                 event_digest, event_type, occurred_at, event_payload)
            VALUES
                (:account, :owner, :provider, :source, :digest, :kind,
                 now(), CAST(:payload AS jsonb))
            """
        ),
        {
            "account": account_id,
            "owner": owner_id,
            "provider": provider,
            "source": f"test-{uuid.uuid4()}",
            "digest": hashlib.sha256(uuid.uuid4().bytes).hexdigest(),
            "kind": event_type,
            "payload": '{"retried": true}' if retried else "{}",
        },
    )




# ---------------------------------------------------------------------------
# بوابة الصلاحيات على مسار الإرسال الحقيقي (١٩ ديسمبر ٢٠٢٦).
# الإرسال لحد تاني غير شات صاحب الحساب لازم تذكرة؛ شات صاحب الحساب مستثنى
# عشان الرد عليه هو المحادثة نفسها.
# ---------------------------------------------------------------------------


async def _grant_ticket(session, *, owner_id, recipient_id, payload_digest):
    from app import tool_permissions as tp

    perms = tp.ToolPermissions(session)
    await perms.ensure_tables()
    args = {"recipient_id": str(recipient_id), "payload_digest": str(payload_digest)}
    ask = await perms.gate(owner_id=str(owner_id), tool_name="telegram.send", args=args)
    decided = await perms.decide(ask_id=ask["ask_id"], choice="always")
    assert decided["verdict"] == tp.RUN


@pytest.mark.asyncio
async def test_telegram_send_without_a_ticket_is_refused(
    db_session,
    db_session_factory,
):
    ids = {
        "owner_id": uuid.uuid4(),
        "account_id": uuid.uuid4(),
        "recipient_id": uuid.uuid4(),
        "outbox_id": uuid.uuid4(),
    }
    await seed_connector(
        db_session, ids, provider="telegram", provider_recipient_id="999000111"
    )
    outbox_id = await create_approved_outbox(db_session, ids, provider="telegram")

    adapter = FakeAdapter()
    worker = build_worker(db_session_factory, adapter)
    await worker.run_once()

    assert adapter.send_count == 0

    row = await get_outbox_row(db_session, outbox_id)
    assert row["status"] != "sent"
    # مش فشل نهائي: بتفضل مسودة معلّقة عشان الموافقة ترجّعها. (١٩ ديسمبر ٢٠٢٦.)
    assert row["status"] == "draft"
    assert row["delivery_outcome"] == "pending"
    assert row["last_delivery_error_code"] == "NeedsPermission"

    asks = (
        await db_session.execute(
            text(
                "SELECT count(*) FROM kemet_tool_asks "
                "WHERE tool_name = 'telegram.send' AND decision = 'pending'"
            )
        )
    ).scalar_one()
    assert asks >= 1


@pytest.mark.asyncio
async def test_telegram_send_passes_with_a_ticket(
    db_session,
    db_session_factory,
):
    ids = {
        "owner_id": uuid.uuid4(),
        "account_id": uuid.uuid4(),
        "recipient_id": uuid.uuid4(),
        "outbox_id": uuid.uuid4(),
    }
    await seed_connector(
        db_session, ids, provider="telegram", provider_recipient_id="999000222"
    )
    outbox_id = await create_approved_outbox(db_session, ids, provider="telegram")

    row = await get_outbox_row(db_session, outbox_id)
    await _grant_ticket(
        db_session,
        owner_id=ids["owner_id"],
        recipient_id=ids["recipient_id"],
        payload_digest=row["payload_digest"],
    )

    adapter = FakeAdapter()
    worker = build_worker(db_session_factory, adapter)
    await worker.run_once()

    assert adapter.send_count == 1
    row = await get_outbox_row(db_session, outbox_id)
    assert row["status"] == "sent"


@pytest.mark.asyncio
async def test_telegram_send_to_the_owner_chat_needs_no_ticket(
    db_session,
    db_session_factory,
    monkeypatch,
):
    from app.config import settings

    own_chat = "999000333"
    monkeypatch.setattr(settings, "auto_reply_chat_id", own_chat, raising=False)

    ids = {
        "owner_id": uuid.uuid4(),
        "account_id": uuid.uuid4(),
        "recipient_id": uuid.uuid4(),
        "outbox_id": uuid.uuid4(),
    }
    await seed_connector(
        db_session, ids, provider="telegram", provider_recipient_id=own_chat
    )
    outbox_id = await create_approved_outbox(db_session, ids, provider="telegram")

    adapter = FakeAdapter()
    worker = build_worker(db_session_factory, adapter)
    await worker.run_once()

    assert adapter.send_count == 1
    row = await get_outbox_row(db_session, outbox_id)
    assert row["status"] == "sent"


@pytest.mark.asyncio
async def test_a_refused_send_tells_the_owner_in_his_own_chat(
    db_session,
    db_session_factory,
    monkeypatch,
):
    """الرفض مابيسكتش: سؤال الموافقة بيروح شات صاحب الحساب نفسه (١٩ ديسمبر ٢٠٢٦)."""
    from app.config import settings

    own_chat = "999000444"
    monkeypatch.setattr(settings, "auto_reply_chat_id", own_chat, raising=False)

    ids = {
        "owner_id": uuid.uuid4(),
        "account_id": uuid.uuid4(),
        "recipient_id": uuid.uuid4(),
        "outbox_id": uuid.uuid4(),
    }
    await seed_connector(
        db_session, ids, provider="telegram", provider_recipient_id="999000555"
    )
    # شات صاحب الحساب نفسه كمستلم تاني على نفس الحساب.
    own_recipient_id = uuid.uuid4()
    await db_session.execute(
        text(
            """
            INSERT INTO kemet_trusted_recipients (
                id, owner_id, connector_account_id, provider,
                provider_recipient_id, display_name, verified_at
            ) VALUES (
                :id, :owner_id, :account_id, 'telegram', :chat, 'Owner chat', now()
            )
            """
        ),
        {
            "id": own_recipient_id,
            "owner_id": ids["owner_id"],
            "account_id": ids["account_id"],
            "chat": own_chat,
        },
    )
    await db_session.commit()

    await create_approved_outbox(db_session, ids, provider="telegram")

    adapter = FakeAdapter()
    worker = build_worker(db_session_factory, adapter)
    await worker.run_once()

    assert adapter.send_count == 0

    notice = (
        await db_session.execute(
            text(
                "SELECT payload->>'text' AS body FROM kemet_connector_outbox "
                "WHERE recipient_id = :r ORDER BY created_at DESC LIMIT 1"
            ),
            {"r": own_recipient_id},
        )
    ).mappings().first()
    assert notice is not None, "مفيش تبليغ اتبعت لصاحب الحساب"
    assert "/allow" in notice["body"]


@pytest.mark.asyncio
async def test_approving_the_ask_sends_the_blocked_message(
    db_session,
    db_session_factory,
):
    """الرفض بيوقف الرسالة، والموافقة بترجّعها للطابور وتتبعت. (١٩ ديسمبر ٢٠٢٦.)"""
    from app import permission_commands
    from app import tool_permissions as tp

    ids = {
        "owner_id": uuid.uuid4(),
        "account_id": uuid.uuid4(),
        "recipient_id": uuid.uuid4(),
        "outbox_id": uuid.uuid4(),
    }
    await seed_connector(
        db_session, ids, provider="telegram", provider_recipient_id="999000777"
    )
    outbox_id = await create_approved_outbox(db_session, ids, provider="telegram")

    adapter = FakeAdapter()
    worker = build_worker(db_session_factory, adapter)
    await worker.run_once()
    assert adapter.send_count == 0

    ask = (
        await db_session.execute(
            text(
                "SELECT id FROM kemet_tool_asks "
                "WHERE tool_name = 'telegram.send' AND decision = 'pending' "
                "ORDER BY asked_at DESC LIMIT 1"
            )
        )
    ).scalar_one()

    answer = await permission_commands.handle(
        db_session, owner_id=str(ids["owner_id"]), body=f"/allow {ask}"
    )
    assert str(ask) in answer

    row = await get_outbox_row(db_session, outbox_id)
    assert row["status"] == "approved"

    await worker.run_once()
    assert adapter.send_count == 1
    row = await get_outbox_row(db_session, outbox_id)
    assert row["status"] == "sent"
