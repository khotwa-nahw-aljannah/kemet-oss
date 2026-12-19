"""App conversations over the API: create, list, read, and stay private."""

from __future__ import annotations

import uuid
from types import SimpleNamespace

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.api import router as api_router
from app.db import get_session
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


async def _owner(session):
    owner_id = uuid.uuid4()
    await session.execute(text("INSERT INTO kemet_users (id) VALUES (:id)"), {"id": owner_id})
    await session.commit()
    return owner_id


async def test_a_new_conversation_shows_up_in_the_list(db_session_factory, db_session):
    owner_id = await _owner(db_session)
    client = _client(db_session_factory, owner_id)

    created = client.post("/api/app-conversations", json={"title": "مراجعة النحو"})
    assert created.status_code == 200
    conversation_id = created.json()["id"]

    listed = client.get("/api/app-conversations")
    assert listed.status_code == 200
    items = listed.json()["items"]
    assert [item["id"] for item in items] == [conversation_id]
    assert items[0]["title"] == "مراجعة النحو"
    assert items[0]["message_count"] == 0


async def test_messages_come_back_in_order(db_session_factory, db_session):
    owner_id = await _owner(db_session)
    client = _client(db_session_factory, owner_id)
    conversation_id = client.post("/api/app-conversations", json={}).json()["id"]

    await db_session.execute(
        text(
            "INSERT INTO kemet_app_messages (conversation_id, owner_id, direction, body, created_at) "
            "VALUES (:c, :o, 'inbound', 'أول', now() - interval '1 minute'), "
            "       (:c, :o, 'outbound', 'تاني', now())"
        ),
        {"c": conversation_id, "o": owner_id},
    )
    await db_session.commit()

    thread = client.get(f"/api/app-conversations/{conversation_id}/messages")
    assert thread.status_code == 200
    assert [item["body"] for item in thread.json()["items"]] == ["أول", "تاني"]


async def test_another_persons_conversation_is_not_readable(db_session_factory, db_session):
    owner_id = await _owner(db_session)
    other_owner = await _owner(db_session)
    client = _client(db_session_factory, owner_id)
    conversation_id = client.post("/api/app-conversations", json={}).json()["id"]

    stranger = _client(db_session_factory, other_owner)
    response = stranger.get(f"/api/app-conversations/{conversation_id}/messages")
    assert response.status_code == 404
    assert stranger.get("/api/app-conversations").json()["items"] == []
