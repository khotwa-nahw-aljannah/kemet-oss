"""Creating a connector account through its own endpoint."""

import uuid
from types import SimpleNamespace

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.auth_service import AuthService
from app.db import get_session
from app.routes.connector_routes import router as connector_router
from app.security import get_current_user

PASSWORD = "correct-horse-battery"


def _client(db_session_factory, owner_id):
    app = FastAPI()
    app.include_router(connector_router)

    async def _session():
        async with db_session_factory() as session:
            yield session

    app.dependency_overrides[get_session] = _session
    app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(
        id=owner_id,
        user_id=owner_id,
    )
    return TestClient(app, raise_server_exceptions=False)


@pytest.mark.asyncio
async def test_create_connector_stores_a_status_the_database_accepts(
    db_session_factory,
    db_session,
):
    """
    The endpoint used to insert a status the table's CHECK constraint does
    not allow, so every account creation failed as a database error. The
    code's status list and the table's list have to agree.
    """
    owner = await AuthService(db_session).register(
        email=f"connector-{uuid.uuid4().hex[:12]}@example.com",
        password=PASSWORD,
        display_name="Connector Owner",
    )

    client = _client(db_session_factory, owner["id"])

    response = client.post(
        "/connectors",
        json={
            "provider": "telegram",
            "external_account_id": f"bot-{uuid.uuid4().hex[:8]}",
            "display_name": "Test bot",
            "credential_ref": "env://KEMET_SECRET_TELEGRAM_TEST",
        },
    )

    assert response.status_code == 201, response.text

    connector = response.json()["connector"]

    assert connector["status"] == "active"
    assert connector["provider"] == "telegram"
