"""البحث في تاريخ الرسائل نفسه (مش العناوين) — ومحدش يشوف رسايل حد تاني."""
from __future__ import annotations

import uuid
from types import SimpleNamespace

import pytest_asyncio
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.api import router as api_router
from app.db import get_session
from app.security import get_current_user
from tests.test_integration_outbox_flow import seed_connector

OWNER = uuid.uuid4()
OTHER = uuid.uuid4()


def make_client(factory, owner=OWNER):
    app = FastAPI()
    app.include_router(api_router)

    async def _session():
        async with factory() as session:
            yield session

    app.dependency_overrides[get_session] = _session
    app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(
        id=str(owner), user_id=str(owner))
    return TestClient(app, raise_server_exceptions=False)


@pytest_asyncio.fixture(loop_scope="function")
async def db_session(db_session_factory):
    async with db_session_factory() as session:
        yield session


async def seed_message(session, owner, body, title="فيزياء"):
    conversation = await session.execute(
        text("INSERT INTO kemet_app_conversations (owner_id, title) "
             "VALUES (:o, :t) RETURNING id"),
        {"o": owner, "t": title},
    )
    conversation_id = conversation.scalar_one()
    await session.execute(
        text("INSERT INTO kemet_app_messages (conversation_id, owner_id, direction, body, status) "
             "VALUES (:c, :o, 'inbound', :b, 'approved')"),
        {"c": conversation_id, "o": owner, "b": body},
    )
    await session.commit()
    return conversation_id


async def test_search_finds_text_inside_messages(db_session, db_session_factory):
    await seed_connector(db_session, {"owner_id": OWNER, "account_id": uuid.uuid4(),
                                      "recipient_id": uuid.uuid4(), "outbox_id": uuid.uuid4()})
    await db_session.commit()
    await seed_message(db_session, OWNER, "الرابطة التساهمية بتربط ذرتين")
    await seed_message(db_session, OWNER, "حل معادلة من الدرجة التانية")
    client = make_client(db_session_factory)

    found = client.get("/api/app-conversations/search?q=التساهمية").json()

    assert found["count"] == 1
    assert "التساهمية" in found["items"][0]["body"]
    assert found["items"][0]["conversation_title"] == "فيزياء"


async def test_search_never_leaks_another_owner(db_session, db_session_factory):
    await seed_connector(db_session, {"owner_id": OWNER, "account_id": uuid.uuid4(),
                                      "recipient_id": uuid.uuid4(), "outbox_id": uuid.uuid4()})
    await db_session.execute(
        text("INSERT INTO kemet_users (id) VALUES (:id) ON CONFLICT (id) DO NOTHING"),
        {"id": OTHER},
    )
    await db_session.commit()
    await seed_message(db_session, OTHER, "سر مكتوب عند حد تاني")
    client = make_client(db_session_factory)

    found = client.get("/api/app-conversations/search?q=سر").json()

    assert found["count"] == 0
