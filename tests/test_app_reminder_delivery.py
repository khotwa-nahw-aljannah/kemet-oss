import json
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from uuid import uuid4

from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text

from app.api import router as chat_router
from app.db import get_session
from app.reminders import fire_due_reminders
from app.reminders_api import router as reminders_router
from app.security import get_current_user


async def test_fresh_account_receives_one_reminder_in_the_thread_it_asked_in(db_session_factory, monkeypatch):
    from app.brain.drafting import BrainService

    monkeypatch.setattr(BrainService, "enabled", property(lambda _: False))
    owner = uuid4()
    async with db_session_factory() as session:
        await session.execute(text("INSERT INTO kemet_users (id) VALUES (:id)"), {"id": owner})
        await session.commit()
    api = FastAPI()
    api.include_router(chat_router)
    api.include_router(reminders_router)

    async def session_override():
        async with db_session_factory() as session:
            yield session

    api.dependency_overrides[get_session] = session_override
    api.dependency_overrides[get_current_user] = lambda: SimpleNamespace(id=owner, user_id=owner)
    async with AsyncClient(transport=ASGITransport(app=api), base_url="http://test") as client:
        other = (await client.post("/api/app-conversations", json={"title": "Other"})).json()["id"]
        thread = (await client.post("/api/app-conversations", json={"title": "Reminder"})).json()["id"]
        turn = await client.post(f"/api/app-conversations/{thread}/ask/stream",
                                 json={"text": "فكرني بعد دقيقة أشرب ميه"})
        assert turn.status_code == 200
        reminders = (await client.get("/api/reminders")).json()["items"]
        assert len(reminders) == 1
        assert reminders[0]["provider"] == "app"
        frames = (json.loads(line[6:]) for line in turn.text.splitlines()
                  if line.startswith("data: {"))
        assert "هيوصلك هنا في التطبيق" in "".join(f.get("delta", "") for f in frames)
        retry = await client.post(f"/api/app-conversations/{thread}/regenerate/stream", json={})
        assert retry.status_code == 400
        due = datetime.now(timezone.utc) + timedelta(minutes=2)
        assert (await fire_due_reminders(db_session_factory, now=due))["fired"] == 1
        assert (await fire_due_reminders(db_session_factory, now=due))["fired"] == 0
        actual = (await client.get(f"/api/app-conversations/{thread}/messages")).json()["items"]
        hits = [item for item in actual if item["body"].startswith("تذكير: ")]
        assert [(item["status"], item["body"]) for item in hits] == [("approved", "تذكير: أشرب ميه")]
        polled = await client.get(f"/api/app-conversations/{thread}/messages?reminders_only=true")
        assert polled.json()["items"] == hits
        assert (await client.get(f"/api/app-conversations/{other}/messages")).json()["items"] == []


async def test_connected_app_reminders_only_target_verified_self_channels(db_session_factory, monkeypatch):
    from app.brain.reminder_intent import handle
    from app.config import settings
    from app.reminders import ReminderRepository
    from tests.test_integration_outbox_flow import seed_connector

    owner = uuid4()
    self_channel = {"owner_id": owner, "account_id": uuid4(), "recipient_id": uuid4()}
    third_party = {"owner_id": owner, "account_id": uuid4(), "recipient_id": uuid4()}
    own_wa = "15550001000"
    monkeypatch.setattr(settings, "auto_reply_chat_id", "")
    monkeypatch.setattr(settings, "auto_reply_whatsapp_number", "")
    async with db_session_factory() as session:
        await seed_connector(session, self_channel, provider_recipient_id=own_wa)
        await seed_connector(session, third_party, provider_recipient_id="15550001001", provider="telegram")
        await session.execute(text(
            "UPDATE kemet_trusted_recipients SET person_id = owner_id WHERE id = :r"
        ), {"r": self_channel["recipient_id"]})
        await session.commit()
        await handle(session, owner, "فكرني بعد دقيقة التطبيق")
        monkeypatch.setattr(settings, "auto_reply_whatsapp_number", own_wa)
        await handle(session, owner, "فكرني بعد دقيقة واتساب")
        rows = await ReminderRepository(session).list(owner_id=owner)
        by_message = {r["message"]: (r["provider"], r["recipient_id"]) for r in rows}
        assert by_message["التطبيق"][0] == "app"
        assert by_message["واتساب"] == ("whatsapp", self_channel["recipient_id"])
        assert all(r["recipient_id"] != third_party["recipient_id"] for r in rows)
    due = datetime.now(timezone.utc) + timedelta(minutes=2)
    counts = await fire_due_reminders(db_session_factory, now=due, own_whatsapp=own_wa)
    assert counts["fired"] == 2
    async with db_session_factory() as session:
        row = (await session.execute(text(
            "SELECT recipient_id, status FROM kemet_connector_outbox WHERE owner_id = :o"
        ), {"o": owner})).one()
        assert tuple(row) == (self_channel["recipient_id"], "approved")
