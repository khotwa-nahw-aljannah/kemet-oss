"""End-to-end checks for the mobile API conversation endpoints.

These call the real router with the auth and session dependencies replaced,
against the same disposable database the rest of the suite uses. They exist
because the conversation list returned 500 for every request: its pagination
parameter was a bare NULL the database could not type, and its cursor was
hardcoded to None so the client could never ask for page two.
"""

import uuid
from types import SimpleNamespace

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.api import router as api_router
from app.db import get_session
from app.security import get_current_user

from tests.test_integration_outbox_flow import (
    create_approved_outbox,
    seed_connector,
)


@pytest.fixture
def identities():
    return {
        "owner_id": uuid.uuid4(),
        "account_id": uuid.uuid4(),
        "recipient_id": uuid.uuid4(),
        "outbox_id": uuid.uuid4(),
    }


@pytest.fixture
def client(db_session_factory, identities):
    app = FastAPI()
    app.include_router(api_router)

    async def _session():
        async with db_session_factory() as session:
            yield session

    app.dependency_overrides[get_session] = _session
    app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(
        id=identities["owner_id"],
        user_id=identities["owner_id"],
    )
    return TestClient(app, raise_server_exceptions=False)


@pytest.mark.asyncio
async def test_conversation_list_returns_items_and_cursor(
    db_session,
    identities,
    client,
):
    await seed_connector(db_session, identities)
    await create_approved_outbox(db_session, identities)

    response = client.get("/api/conversations")

    assert response.status_code == 200
    body = response.json()
    assert len(body["items"]) == 1
    assert body["items"][0]["recipient_id"] == str(identities["recipient_id"])
    assert "next_before" in body


@pytest.mark.asyncio
async def test_conversation_messages_are_readable(
    db_session,
    identities,
    client,
):
    await seed_connector(db_session, identities)
    await create_approved_outbox(db_session, identities)

    response = client.get(
        f"/api/conversations/{identities['recipient_id']}/messages"
    )

    assert response.status_code == 200
    body = response.json()
    assert len(body["items"]) == 1
    assert body["next_before"] is None
    assert body["next_before_id"] is None
