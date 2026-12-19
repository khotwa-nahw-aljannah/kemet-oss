"""The streaming app answer must not break for a probe account.

The probe flag was first read from `user` inside the generator, which does not
have it, and every app-chat answer came back {"status": "failed", "detail":
"NameError"} in production for two minutes.
"""

import uuid

from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text

from app.api import router as api_router
from app.brain.drafting import BrainService
from app.db import get_session
from app.security import get_current_user


async def test_a_probe_account_gets_a_streamed_answer_not_a_failure(db_session, monkeypatch):
    user_id = uuid.uuid4()
    conversation = uuid.uuid4()
    await db_session.execute(
        text("INSERT INTO kemet_users (id, email) VALUES (:i, :e)"),
        {"i": user_id, "e": "qa-9@example.com"},
    )
    await db_session.execute(
        text("INSERT INTO kemet_app_conversations (id, owner_id, title) "
             "VALUES (:c, :o, 'س')"),
        {"c": conversation, "o": user_id},
    )
    await db_session.commit()

    async def fake_answer(self, **kwargs):
        return {"status": "drafted", "message_id": str(uuid.uuid4()), "reply": "تمام"}

    monkeypatch.setattr(BrainService, "answer_in_app", fake_answer)

    app = FastAPI()
    app.include_router(api_router)

    async def _session():
        yield db_session

    app.dependency_overrides[get_current_user] = lambda: type(
        "U", (), {"id": str(user_id), "user_id": str(user_id)})()
    app.dependency_overrides[get_session] = _session

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.post(
            f"/api/app-conversations/{conversation}/ask/stream",
            json={"text": "كام سعر الدولار النهاردة؟"},
        )
    assert response.status_code == 200
    assert '"failed"' not in response.text
    assert "drafting" in response.text
