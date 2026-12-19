"""
The claim and the reply are one unit of work.

The update is marked processed before any reply exists today, so a reply that
dies leaves an event nothing will ever retry: the provider's retry is answered
as a duplicate. These tests hold the rule that a failed reply leaves the event
retryable and the retry actually answers.
"""

from __future__ import annotations

import asyncio
import os
import time

from types import SimpleNamespace

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

import app.telegram_webhook as telegram_webhook
from app.db import get_session
from app.telegram_webhook import router as telegram_router
from tests.test_integration_outbox_flow import (  # noqa: F401
    identities,
    seed_connector,
)

SECRET = "replay-secret"


async def _seed(db_session_factory, identities):
    async with db_session_factory() as session:
        await seed_connector(
            session,
            identities,
            provider="telegram",
            provider_recipient_id=str(CHAT),
        )


async def _processing_status(db_session_factory):
    async with db_session_factory() as session:
        return (
            await session.execute(
                text(
                    """
                    SELECT processing_status
                    FROM kemet_connector_webhook_events
                    WHERE source_event_id = '900001'
                    """
                )
            )
        ).scalar()

CHAT = 1553990478


def _update(update_id: int) -> dict:
    return {
        "update_id": update_id,
        "message": {
            "message_id": update_id,
            "date": int(time.time()),
            "chat": {"id": CHAT, "type": "private"},
            "from": {
                "id": CHAT,
                "is_bot": False,
                "first_name": "Ahmed",
                "language_code": "ar",
            },
            "text": "بكام اشتراك نتفليكس في مصر؟",
        },
    }


def _client(db_session_factory) -> TestClient:
    app = FastAPI()

    async def _test_session():
        async with db_session_factory() as session:
            yield session

    # The route takes its session from the app's global engine, which points at
    # the deployment DSN. The test database goes in its place.
    app.dependency_overrides[get_session] = _test_session
    app.state.session_factory = db_session_factory
    app.state.settings = SimpleNamespace(
        telegram_webhook_secret=SECRET,
        max_request_bytes=1_000_000,
    )
    app.include_router(telegram_router)
    return TestClient(app, raise_server_exceptions=False)


def _post(client, update_id):
    return client.post(
        "/webhooks/telegram",
        json=_update(update_id),
        headers={"X-Telegram-Bot-Api-Secret-Token": SECRET},
    )


def test_a_failed_reply_leaves_the_update_retryable(identities, monkeypatch):
    # Own engine and one loop per call: the conftest factory is bound to the
    # fixtures' loop, which a sync test cannot share.
    engine = create_async_engine(
        os.environ["KEMET_TEST_DATABASE_URL"], poolclass=NullPool
    )
    db_session_factory = async_sessionmaker(engine, expire_on_commit=False)
    # Sync test on purpose: the route is driven by the sync TestClient, and an
    # async test around it closes pooled asyncpg connections on the wrong loop.
    asyncio.run(_seed(db_session_factory, identities))

    # The route reads the secret from the module settings, not from app state.
    monkeypatch.setattr(
        telegram_webhook.settings,
        "telegram_webhook_secret",
        SECRET,
        raising=False,
    )

    original = telegram_webhook.handle_telegram_message
    seen = []

    async def blows_up(request, *, account, update):
        seen.append(update["update_id"])
        raise RuntimeError("drafting blew up")

    telegram_webhook.handle_telegram_message = blows_up
    try:
        first = _post(_client(db_session_factory), 900001)
    finally:
        telegram_webhook.handle_telegram_message = original

    assert first.status_code >= 500

    status = asyncio.run(_processing_status(db_session_factory))

    # The reply never happened, so the event must not look finished.
    assert status != "processed"

    async def answers(request, *, account, update):
        seen.append(update["update_id"])
        return "skipped"

    telegram_webhook.handle_telegram_message = answers
    try:
        second = _post(_client(db_session_factory), 900001)
    finally:
        telegram_webhook.handle_telegram_message = original

    # The provider's retry must be answered, not dismissed as a duplicate of
    # an event that never produced a reply.
    assert second.status_code == 200
    assert second.json().get("duplicate") is not True
    assert seen == [900001, 900001]

    asyncio.run(engine.dispose())


def test_a_stale_retry_does_not_resurrect_an_old_reply(identities, monkeypatch):
    engine = create_async_engine(
        os.environ["KEMET_TEST_DATABASE_URL"], poolclass=NullPool
    )
    db_session_factory = async_sessionmaker(engine, expire_on_commit=False)
    asyncio.run(_seed(db_session_factory, identities))

    monkeypatch.setattr(
        telegram_webhook.settings,
        "telegram_webhook_secret",
        SECRET,
        raising=False,
    )

    original = telegram_webhook.handle_telegram_message
    seen = []

    async def blows_up(request, *, account, update):
        seen.append(update["update_id"])
        raise RuntimeError("drafting blew up")

    telegram_webhook.handle_telegram_message = blows_up
    try:
        assert _post(_client(db_session_factory), 900001).status_code >= 500
    finally:
        telegram_webhook.handle_telegram_message = original

    async def answers(request, *, account, update):
        seen.append(update["update_id"])
        return "skipped"

    telegram_webhook.handle_telegram_message = answers
    try:
        # The conversation moves on.
        assert _post(_client(db_session_factory), 900002).status_code == 200
        # Now the old failed update is retried. It must not be answered.
        retried = _post(_client(db_session_factory), 900001)
    finally:
        telegram_webhook.handle_telegram_message = original

    assert retried.status_code == 200
    assert retried.json().get("duplicate") is True
    assert seen == [900001, 900002]

    asyncio.run(engine.dispose())


def _settings():
    return SimpleNamespace(
        telegram_webhook_secret=SECRET,
        max_request_bytes=1_000_000,
        data_dir="/tmp/kemet-test-data",
    )


async def _account(db_session_factory):
    async with db_session_factory() as session:
        row = (
            await session.execute(
                text(
                    """
                    SELECT *
                    FROM kemet_connector_accounts
                    WHERE provider = 'telegram'
                    ORDER BY created_at DESC
                    LIMIT 1
                    """
                )
            )
        ).mappings().first()
        return dict(row)


def _fake_request(db_session_factory):
    state = SimpleNamespace(
        session_factory=db_session_factory, settings=_settings()
    )
    return SimpleNamespace(app=SimpleNamespace(state=state))


def test_a_turn_that_ends_failed_leaves_the_update_retryable(
    identities, monkeypatch
):
    """A model failure is the brain's own "failed", not an exception.

    The route used to mark every outcome processed, so this one event turned
    into silence with no record: the retry arrived, saw "processed", and was
    answered as a duplicate.
    """
    engine = create_async_engine(
        os.environ["KEMET_TEST_DATABASE_URL"], poolclass=NullPool
    )
    db_session_factory = async_sessionmaker(engine, expire_on_commit=False)
    asyncio.run(_seed(db_session_factory, identities))

    monkeypatch.setattr(
        telegram_webhook.settings,
        "telegram_webhook_secret",
        SECRET,
        raising=False,
    )

    original = telegram_webhook.handle_telegram_message

    async def fails_softly(request, *, account, update):
        return "failed"

    telegram_webhook.handle_telegram_message = fails_softly
    try:
        response = _post(_client(db_session_factory), 900001)
    finally:
        telegram_webhook.handle_telegram_message = original

    # 200 tells Telegram the update is delivered and it never comes back.
    assert response.status_code == 503
    status = asyncio.run(_processing_status(db_session_factory))

    # Nothing was answered, so the event must not look finished.
    assert status == "failed"

    asyncio.run(engine.dispose())


def test_a_retry_drafts_when_the_inbound_row_has_no_reply(
    identities, monkeypatch
):
    """The inbound row is committed before drafting.

    A turn that died after that insert leaves a row and no reply, and the
    provider's retry used to stop at "duplicate" because the row existed.
    """
    engine = create_async_engine(
        os.environ["KEMET_TEST_DATABASE_URL"], poolclass=NullPool
    )
    db_session_factory = async_sessionmaker(engine, expire_on_commit=False)
    asyncio.run(_seed(db_session_factory, identities))
    account = asyncio.run(_account(db_session_factory))

    from app.brain import drafting as drafting_module

    calls = []

    async def fake_draft(self, **kwargs):
        calls.append(kwargs.get("provider_message_id"))
        return {"status": "drafted", "reply": "تمام"}

    monkeypatch.setattr(
        drafting_module.BrainService, "draft_for_inbound", fake_draft
    )
    request = _fake_request(db_session_factory)

    first = asyncio.run(
        telegram_webhook.handle_telegram_message(
            request, account=account, update=_update(900001)
        )
    )
    second = asyncio.run(
        telegram_webhook.handle_telegram_message(
            request, account=account, update=_update(900001)
        )
    )

    assert first == "drafted"
    # The second pass is the provider retrying a turn that never answered.
    assert second == "drafted"
    assert calls == [f"{CHAT}:900001", f"{CHAT}:900001"]

    asyncio.run(engine.dispose())


def test_a_retry_is_a_duplicate_when_the_reply_is_already_drafted(
    identities, monkeypatch
):
    """The other half of the rule: a reply that exists is never sent twice."""
    engine = create_async_engine(
        os.environ["KEMET_TEST_DATABASE_URL"], poolclass=NullPool
    )
    db_session_factory = async_sessionmaker(engine, expire_on_commit=False)
    asyncio.run(_seed(db_session_factory, identities))
    account = asyncio.run(_account(db_session_factory))

    from uuid import UUID

    from app.outbox_repository import OutboxRepository

    async def seed_reply():
        async with db_session_factory() as session:
            recipient_id = (
                await session.execute(
                    text(
                        """
                        SELECT id FROM kemet_trusted_recipients
                        WHERE connector_account_id = :a
                          AND provider = 'telegram'
                        LIMIT 1
                        """
                    ),
                    {"a": account["id"]},
                )
            ).scalar()
            await OutboxRepository(session).create_draft(
                owner_id=UUID(str(account["owner_id"])),
                connector_account_id=UUID(str(account["id"])),
                recipient_id=recipient_id,
                provider="telegram",
                message_kind="text",
                payload={"text": "تمام"},
                idempotency_key=f"brain:telegram:{CHAT}:900001",
            )
            # An answer is a reply that was accepted for delivery, not one
            # sitting unapproved: the approval step swallows its own failure,
            # and a stuck draft never reaches him. That case is covered by
            # test_a_draft_that_was_never_approved_is_not_an_answer.
            await session.execute(
                text(
                    "UPDATE public.kemet_connector_outbox "
                    "SET status = 'approved' WHERE idempotency_key = :k"
                ),
                {"k": f"brain:telegram:{CHAT}:900001"},
            )
            await session.commit()

    from app.brain import drafting as drafting_module

    calls = []

    async def fake_draft(self, **kwargs):
        calls.append(kwargs.get("provider_message_id"))
        return {"status": "drafted", "reply": "تمام"}

    monkeypatch.setattr(
        drafting_module.BrainService, "draft_for_inbound", fake_draft
    )
    request = _fake_request(db_session_factory)

    # The first pass is a real turn: it writes the inbound row and drafts.
    first = asyncio.run(
        telegram_webhook.handle_telegram_message(
            request, account=account, update=_update(900001)
        )
    )
    assert first == "drafted"
    assert calls == [f"{CHAT}:900001"]

    # Now the reply exists. The same message arriving again is a duplicate
    # and must not be answered twice.
    asyncio.run(seed_reply())
    calls.clear()

    second = asyncio.run(
        telegram_webhook.handle_telegram_message(
            request, account=account, update=_update(900001)
        )
    )

    assert second == "duplicate"
    assert calls == []

    asyncio.run(engine.dispose())


def test_a_draft_that_was_never_approved_is_not_an_answer(identities):
    """A row stuck in draft answered nothing, so the retry must fall through.

    The approval step swallows its own failure, so a draft can sit there
    unapproved and never be sent. Treating that row as the answer settles the
    event and leaves him in silence with a clean ledger.
    """
    from uuid import UUID

    from app.outbox_repository import OutboxRepository
    from app.telegram_webhook import reply_exists

    engine = create_async_engine(
        os.environ["KEMET_TEST_DATABASE_URL"], poolclass=NullPool
    )
    db_session_factory = async_sessionmaker(engine, expire_on_commit=False)
    asyncio.run(_seed(db_session_factory, identities))
    account = asyncio.run(_account(db_session_factory))
    key = f"brain:telegram:{CHAT}:900002"

    async def check():
        async with db_session_factory() as session:
            recipient_id = (
                await session.execute(
                    text(
                        "SELECT id FROM kemet_trusted_recipients "
                        "WHERE connector_account_id = :a "
                        "AND provider = 'telegram' LIMIT 1"
                    ),
                    {"a": account["id"]},
                )
            ).scalar()
            await OutboxRepository(session).create_draft(
                owner_id=UUID(str(account["owner_id"])),
                connector_account_id=UUID(str(account["id"])),
                recipient_id=recipient_id,
                provider="telegram",
                message_kind="text",
                payload={"text": "تمام"},
                idempotency_key=key,
            )
            await session.commit()
            before = await reply_exists(
                session,
                account_id=account["id"],
                provider_message_id=f"{CHAT}:900002",
            )
            await session.execute(
                text(
                    "UPDATE public.kemet_connector_outbox "
                    "SET status = 'approved' WHERE idempotency_key = :k"
                ),
                {"k": key},
            )
            await session.commit()
            after = await reply_exists(
                session,
                account_id=account["id"],
                provider_message_id=f"{CHAT}:900002",
            )
            return before, after

    before, after = asyncio.run(check())

    assert before is False
    assert after is True


def test_a_failed_send_counts_as_an_answer(identities):
    """A permanently failed send must not become a retry loop.

    A blocked bot or a deleted chat fails every time. If 'failed' is not an
    answer, the retry re-drafts, conflicts on the key, the turn fails, the
    webhook answers 503, and Telegram retries for ever, one model call a
    round. The turn finished; a failed send belongs to reconciliation.
    """
    from uuid import UUID

    from app.outbox_repository import OutboxRepository
    from app.telegram_webhook import reply_exists

    engine = create_async_engine(
        os.environ["KEMET_TEST_DATABASE_URL"], poolclass=NullPool
    )
    db_session_factory = async_sessionmaker(engine, expire_on_commit=False)
    asyncio.run(_seed(db_session_factory, identities))
    account = asyncio.run(_account(db_session_factory))
    key = f"brain:telegram:{CHAT}:900003"

    async def check():
        async with db_session_factory() as session:
            recipient_id = (
                await session.execute(
                    text(
                        "SELECT id FROM kemet_trusted_recipients "
                        "WHERE connector_account_id = :a "
                        "AND provider = 'telegram' LIMIT 1"
                    ),
                    {"a": account["id"]},
                )
            ).scalar()
            await OutboxRepository(session).create_draft(
                owner_id=UUID(str(account["owner_id"])),
                connector_account_id=UUID(str(account["id"])),
                recipient_id=recipient_id,
                provider="telegram",
                message_kind="text",
                payload={"text": "تمام"},
                idempotency_key=key,
            )
            await session.execute(
                text(
                    "UPDATE public.kemet_connector_outbox "
                    "SET status = 'failed' WHERE idempotency_key = :k"
                ),
                {"k": key},
            )
            await session.commit()
            return await reply_exists(
                session,
                account_id=account["id"],
                provider_message_id=f"{CHAT}:900003",
            )

    assert asyncio.run(check()) is True
