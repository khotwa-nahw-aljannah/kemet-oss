"""الرد المتدفّق داخل محادثة التطبيق: نفس قواعد /ask، بس الرد بينزل وهو بيتكتب.

القواعد تحت الاختبار: مفيش وصول لمحادثة حد تاني (404)، رسالة فاضية مرفوضة،
الشكل SSE صحيح (drafting → deltas → done → [DONE])، والمسار القديم /ask
فاضل شغال زي ما هو.
"""
from __future__ import annotations

import uuid
from types import SimpleNamespace

import pytest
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


async def _conversation(session, owner_id):
    row = await session.execute(
        text("INSERT INTO kemet_app_conversations (owner_id) VALUES (:o) RETURNING id"),
        {"o": owner_id},
    )
    conversation_id = row.scalar_one()
    await session.commit()
    return conversation_id


async def test_stream_shape_starts_with_drafting_and_ends_with_done(db_session_factory, db_session):
    owner_id = await _owner(db_session)
    conversation_id = await _conversation(db_session, owner_id)
    client = _client(db_session_factory, owner_id)

    with client.stream(
        "POST", f"/api/app-conversations/{conversation_id}/ask/stream",
        json={"text": "اشرحلي الرابطة التساهمية"},
    ) as response:
        assert response.status_code == 200
        assert response.headers["content-type"].startswith("text/event-stream")
        body = "".join(response.iter_text())

    frames = [line for line in body.splitlines() if line.startswith("data:")]
    assert frames, "لازم يكون فيه إطارات SSE"
    assert '"drafting"' in frames[0]
    assert frames[-1].strip() == "data: [DONE]"
    assert any('"delta"' in frame for frame in frames)      # فيه نص نزل
    assert any('"done": true' in frame for frame in frames)


async def test_another_owners_conversation_is_not_found(db_session_factory, db_session):
    mine = await _owner(db_session)
    theirs = await _owner(db_session)
    conversation_id = await _conversation(db_session, theirs)
    client = _client(db_session_factory, mine)

    response = client.post(f"/api/app-conversations/{conversation_id}/ask/stream",
                           json={"text": "سؤال"})
    assert response.status_code == 404


async def test_empty_text_is_refused(db_session_factory, db_session):
    owner_id = await _owner(db_session)
    conversation_id = await _conversation(db_session, owner_id)
    client = _client(db_session_factory, owner_id)

    response = client.post(f"/api/app-conversations/{conversation_id}/ask/stream",
                           json={"text": "   "})
    assert response.status_code == 400


async def test_the_old_ask_endpoint_still_works(db_session_factory, db_session):
    """المسار القديم فاضل زي ما هو — الـstreaming إضافة مش بديل."""
    owner_id = await _owner(db_session)
    conversation_id = await _conversation(db_session, owner_id)
    client = _client(db_session_factory, owner_id)

    response = client.post(f"/api/app-conversations/{conversation_id}/ask",
                           json={"text": "سؤال"})
    assert response.status_code == 200
    assert "status" in response.json()
