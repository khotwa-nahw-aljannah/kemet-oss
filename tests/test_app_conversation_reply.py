"""A reply inside an app conversation is a draft, and approval is what counts."""

from __future__ import annotations

import uuid
from types import SimpleNamespace

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.api import router as api_router
from app.brain import drafting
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


def test_a_reply_is_stored_as_a_draft_and_approval_flips_it(
    db_session_factory, db_session, monkeypatch
):
    import asyncio

    owner_id = asyncio.get_event_loop().run_until_complete(_owner(db_session))
    client = _client(db_session_factory, owner_id)
    conversation_id = client.post("/api/app-conversations", json={"title": "نحو"}).json()["id"]

    async def fake_answer(self, *, owner_id, conversation_id, inbound_text):
        await self.session.execute(
            text(
                "INSERT INTO kemet_app_messages (conversation_id, owner_id, direction, body) "
                "VALUES (:c, :o, 'inbound', :b)"
            ),
            {"c": conversation_id, "o": owner_id, "b": inbound_text},
        )
        stored = await self.session.execute(
            text(
                "INSERT INTO kemet_app_messages (conversation_id, owner_id, direction, body, status) "
                "VALUES (:c, :o, 'outbound', 'رد تجريبي', 'draft') RETURNING id"
            ),
            {"c": conversation_id, "o": owner_id},
        )
        await self.session.commit()
        return {"status": "drafted", "message_id": str(stored.scalar_one())}

    monkeypatch.setattr(drafting.BrainService, "answer_in_app", fake_answer)

    asked = client.post(f"/api/app-conversations/{conversation_id}/ask", json={"text": "اشرحلي"})
    assert asked.status_code == 200
    body = asked.json()
    assert body["status"] == "drafted"

    thread = client.get(f"/api/app-conversations/{conversation_id}/messages").json()["items"]
    statuses = {item["direction"]: item["status"] for item in thread}
    assert statuses["outbound"] == "draft"
    assert statuses["inbound"] == "approved"

    approved = client.post(f"/api/app-messages/{body['message_id']}/approve")
    assert approved.status_code == 200
    after = client.get(f"/api/app-conversations/{conversation_id}/messages").json()["items"]
    assert [item["status"] for item in after if item["direction"] == "outbound"] == ["approved"]


def test_an_empty_question_is_refused(db_session_factory, db_session):
    import asyncio

    owner_id = asyncio.get_event_loop().run_until_complete(_owner(db_session))
    client = _client(db_session_factory, owner_id)
    conversation_id = client.post("/api/app-conversations", json={}).json()["id"]
    assert client.post(
        f"/api/app-conversations/{conversation_id}/ask", json={"text": "  "}
    ).status_code == 400


def test_another_persons_draft_cannot_be_approved(db_session_factory, db_session):
    import asyncio

    owner_id = asyncio.get_event_loop().run_until_complete(_owner(db_session))
    other = asyncio.get_event_loop().run_until_complete(_owner(db_session))
    client = _client(db_session_factory, owner_id)
    conversation_id = client.post("/api/app-conversations", json={}).json()["id"]
    asyncio.get_event_loop().run_until_complete(
        db_session.execute(
            text(
                "INSERT INTO kemet_app_messages (conversation_id, owner_id, direction, body, status) "
                "VALUES (:c, :o, 'outbound', 'رد', 'draft') RETURNING id"
            ),
            {"c": conversation_id, "o": owner_id},
        )
    )
    asyncio.get_event_loop().run_until_complete(db_session.commit())
    message_id = asyncio.get_event_loop().run_until_complete(
        db_session.execute(
            text("SELECT id FROM kemet_app_messages WHERE conversation_id = :c"),
            {"c": conversation_id},
        )
    ).scalar_one()

    stranger = _client(db_session_factory, other)
    assert stranger.post(f"/api/app-messages/{message_id}/approve").status_code == 404
