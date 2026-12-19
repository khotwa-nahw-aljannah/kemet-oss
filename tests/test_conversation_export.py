"""تصدير المحادثة Markdown من السيرفر.

التصدير القديم كان JSON من المتصفح بس، وده مش ملف ينفع حد يقراه. ده ملف
Markdown بيتبني على السيرفر من رسايل المحادثة نفسها، وبيتحمّل زي أي ملف.
"""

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


def _identities(owner):
    return {"owner_id": owner, "account_id": uuid.uuid4(),
            "recipient_id": uuid.uuid4(), "outbox_id": uuid.uuid4()}


@pytest_asyncio.fixture(loop_scope="function")
async def db_session(db_session_factory):
    async with db_session_factory() as session:
        yield session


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


async def _conversation(session, owner, title="الرابطة التساهمية"):
    row = await session.execute(text(
        "INSERT INTO kemet_app_conversations (owner_id, title) VALUES (:o, :t)"
        " RETURNING id"), {"o": owner, "t": title})
    conversation_id = row.scalar()
    await session.execute(text(
        "INSERT INTO kemet_app_messages (conversation_id, owner_id, direction, body)"
        " VALUES (:c, :o, 'inbound', 'اشرح الرابطة التساهمية')"),
        {"c": conversation_id, "o": owner})
    await session.execute(text(
        "INSERT INTO kemet_app_messages (conversation_id, owner_id, direction, body)"
        " VALUES (:c, :o, 'outbound', 'هي مشاركة إلكترونات بين ذرتين.')"),
        {"c": conversation_id, "o": owner})
    await session.commit()
    return conversation_id


async def test_the_export_is_a_markdown_file_with_the_whole_thread(db_session, db_session_factory):
    await seed_connector(db_session, _identities(OWNER))
    conversation_id = await _conversation(db_session, OWNER)
    client = make_client(db_session_factory)

    response = client.get(f"/api/app-conversations/{conversation_id}/export.md")

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/markdown")
    assert "attachment" in response.headers["content-disposition"]
    body = response.text
    assert body.startswith("# الرابطة التساهمية")
    assert "**أنت**" in body and "**كيميت**" in body
    assert "اشرح الرابطة التساهمية" in body
    assert "مشاركة إلكترونات" in body


async def test_someone_elses_conversation_is_not_exported(db_session, db_session_factory):
    await seed_connector(db_session, _identities(OWNER))
    await db_session.execute(
        text("INSERT INTO kemet_users (id, email) VALUES (:i, :e)"),
        {"i": OTHER, "e": "other-%s@example.com" % str(OTHER)[:8]})
    conversation_id = await _conversation(db_session, OTHER)
    client = make_client(db_session_factory)

    response = client.get(f"/api/app-conversations/{conversation_id}/export.md")

    assert response.status_code == 404
