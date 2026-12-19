"""إعادة توليد آخر رد: بيسأل آخر سؤال تاني، والرد القديم بيتعلّم superseded."""
from __future__ import annotations

import uuid
from types import SimpleNamespace

import pytest_asyncio
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.api import router as api_router
from app.brain import drafting as drafting_module
from app.db import get_session
from app.security import get_current_user
from tests.test_integration_outbox_flow import seed_connector

OWNER = uuid.uuid4()


def make_client(factory):
    app = FastAPI()
    app.include_router(api_router)

    async def _session():
        async with factory() as session:
            yield session

    app.dependency_overrides[get_session] = _session
    app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(
        id=str(OWNER), user_id=str(OWNER))
    return TestClient(app, raise_server_exceptions=True)


@pytest_asyncio.fixture(loop_scope="function")
async def db_session(db_session_factory):
    async with db_session_factory() as session:
        yield session


async def seed_conversation(session):
    await seed_connector(session, {"owner_id": OWNER, "account_id": uuid.uuid4(),
                                   "recipient_id": uuid.uuid4(), "outbox_id": uuid.uuid4()})
    conversation = await session.execute(
        text("INSERT INTO kemet_app_conversations (owner_id, title) "
             "VALUES (:o, 'كيمياء') RETURNING id"), {"o": OWNER})
    conversation_id = conversation.scalar_one()
    await session.execute(
        text("INSERT INTO kemet_app_messages (conversation_id, owner_id, direction, body, status) "
             "VALUES (:c, :o, 'inbound', 'اشرح الرابطة التساهمية', 'approved')"),
        {"c": conversation_id, "o": OWNER})
    old = await session.execute(
        text("INSERT INTO kemet_app_messages (conversation_id, owner_id, direction, body, status) "
             "VALUES (:c, :o, 'outbound', 'رد قديم', 'draft') RETURNING id"),
        {"c": conversation_id, "o": OWNER})
    await session.commit()
    return conversation_id, old.scalar_one()


async def test_regenerate_reuses_the_last_question_and_supersedes_the_old_reply(
    db_session, db_session_factory, monkeypatch
):
    conversation_id, old_reply = await seed_conversation(db_session)
    seen = {}

    async def fake_answer(self, *, owner_id, conversation_id, inbound_text):
        seen["question"] = inbound_text
        return {"status": "drafted", "reply": "رد جديد تمامًا",
                "message_id": str(uuid.uuid4())}

    monkeypatch.setattr(drafting_module.BrainService, "answer_in_app", fake_answer)
    client = make_client(db_session_factory)

    with client.stream("POST", f"/api/app-conversations/{conversation_id}/regenerate/stream",
                       json={}) as response:
        assert response.status_code == 200
        body = "".join(response.iter_text())

    assert seen["question"] == "اشرح الرابطة التساهمية"     # نفس آخر سؤال
    # الرد بينزل متدفّق (كلمتين كلمتين) — فبنتأكد من أجزائه
    assert "رد جديد" in body and "تمامًا" in body
    assert '"done": true' in body

    async with db_session_factory() as check:
        status = await check.execute(
            text("SELECT status FROM kemet_app_messages WHERE id = :i"), {"i": old_reply})
        assert status.scalar_one() == "superseded"


async def test_regenerate_without_a_question_is_a_clear_400(db_session, db_session_factory):
    await seed_connector(db_session, {"owner_id": OWNER, "account_id": uuid.uuid4(),
                                      "recipient_id": uuid.uuid4(), "outbox_id": uuid.uuid4()})
    conversation = await db_session.execute(
        text("INSERT INTO kemet_app_conversations (owner_id, title) "
             "VALUES (:o, 'فاضية') RETURNING id"), {"o": OWNER})
    await db_session.commit()
    client = make_client(db_session_factory)

    response = client.post(
        f"/api/app-conversations/{conversation.scalar_one()}/regenerate/stream", json={})

    assert response.status_code == 400
