"""POST /conversations/{id}/regenerate: new preview, old one cancelled, nothing sent."""

from __future__ import annotations

import uuid
from types import SimpleNamespace

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.api import router as api_router
from app.brain import drafting
from app.db import get_session
from app.outbox_repository import OutboxRepository
from app.security import get_current_user


def _client(db_session_factory, owner_id):
    app = FastAPI()
    app.include_router(api_router)

    async def _session():
        async with db_session_factory() as session:
            yield session

    app.dependency_overrides[get_session] = _session
    app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(
        id=owner_id, user_id=owner_id
    )
    return TestClient(app, raise_server_exceptions=False)


async def _seed(session):
    owner_id = uuid.uuid4()
    connector_id = uuid.uuid4()
    recipient_id = uuid.uuid4()
    await session.execute(text("INSERT INTO kemet_users (id) VALUES (:id)"), {"id": owner_id})
    await session.execute(
        text(
            "INSERT INTO kemet_connector_accounts "
            "(id, owner_id, provider, external_account_id, credential_ref) "
            "VALUES (:c, :o, 'telegram', :ext, 'secret://telegram')"
        ),
        {"c": connector_id, "o": owner_id, "ext": f"bot-{connector_id}"},
    )
    await session.execute(
        text(
            "INSERT INTO kemet_trusted_recipients "
            "(id, owner_id, connector_account_id, provider, provider_recipient_id) "
            "VALUES (:r, :o, :c, 'telegram', :handle)"
        ),
        {"r": recipient_id, "o": owner_id, "c": connector_id, "handle": f"u-{recipient_id}"},
    )
    await session.commit()
    return owner_id, connector_id, recipient_id


async def _draft(session, owner_id, connector_id, recipient_id, value):
    draft = await OutboxRepository(session).create_draft(
        owner_id=owner_id,
        connector_account_id=connector_id,
        recipient_id=recipient_id,
        provider="telegram",
        message_kind="text",
        payload={"text": value},
        idempotency_key=f"regen-route:{value}",
    )
    await session.commit()
    return draft


def test_an_unknown_conversation_is_not_found(db_session_factory):
    client = _client(db_session_factory, uuid.uuid4())
    response = client.post(f"/api/conversations/{uuid.uuid4()}/regenerate")
    assert response.status_code == 404


async def test_regenerate_cancels_and_returns_a_fresh_draft(
    db_session_factory, db_session, monkeypatch
):
    owner_id, connector_id, recipient_id = await _seed(db_session)
    old = await _draft(db_session, owner_id, connector_id, recipient_id, "القديم")

    async def fake_draft(self, **kwargs):
        return {"status": "drafted", "outbox_id": "new"}

    monkeypatch.setattr(drafting.BrainService, "draft_for_conversation", fake_draft)

    client = _client(db_session_factory, owner_id)
    response = client.post(f"/api/conversations/{recipient_id}/regenerate")

    assert response.status_code == 200
    body = response.json()
    assert body["cancelled"] == 1
    assert body["result"]["status"] == "drafted"

    status = await db_session.execute(
        text("SELECT status FROM kemet_connector_outbox WHERE id = :id"),
        {"id": old["id"]},
    )
    assert status.scalar_one() == "cancelled"
