"""GET /api/briefing: what needs the owner in the next 24 hours."""

from datetime import datetime, timedelta
from types import SimpleNamespace
from zoneinfo import ZoneInfo

import uuid

import pytest
import pytest_asyncio
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.briefing import build_summary, fire_due_briefings, render_text
from app.briefing_api import router as briefing_router
from app.db import get_session
from app.outbox_repository import OutboxRepository
from app.reminders_api import router as reminders_router
from app.security import get_current_user
from tests.test_integration_outbox_flow import seed_connector


@pytest_asyncio.fixture(loop_scope="function")
async def db_session(db_session_factory):
    async with db_session_factory() as session:
        yield session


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
    app.include_router(reminders_router)
    app.include_router(briefing_router)

    async def _session():
        async with db_session_factory() as session:
            yield session

    app.dependency_overrides[get_session] = _session
    app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(
        id=identities["owner_id"], user_id=identities["owner_id"]
    )
    return TestClient(app, raise_server_exceptions=False)


def test_summary_text_is_plain_arabic():
    assert "مفيش" in build_summary(0, 0, 0)
    assert "2 تذكير" in build_summary(2, 0, 0)
    assert "رد مستني" in build_summary(0, 3, 0)
    assert "جهة اتصال" in build_summary(0, 0, 1)


async def test_briefing_lists_only_the_next_24_hours_and_waiting_drafts(
    db_session, identities, client
):
    await seed_connector(db_session, identities)
    await db_session.commit()

    cairo = ZoneInfo("Africa/Cairo")
    soon = (datetime.now(cairo) + timedelta(hours=3)).replace(tzinfo=None)
    later = (datetime.now(cairo) + timedelta(days=3)).replace(tzinfo=None)
    for message, when in (("قريب", soon), ("بعيد", later)):
        r = client.post(
            "/api/reminders",
            json={
                "recipient_id": str(identities["recipient_id"]),
                "message": message,
                "at": when.strftime("%Y-%m-%dT%H:%M"),
            },
        )
        assert r.status_code == 201, r.text

    await OutboxRepository(db_session).create_draft(
        owner_id=identities["owner_id"],
        connector_account_id=identities["account_id"],
        recipient_id=identities["recipient_id"],
        provider="whatsapp",
        message_kind="text",
        payload={"text": "رد مقترح"},
        idempotency_key="briefing-test-1",
    )
    await db_session.commit()

    body = client.get("/api/briefing").json()
    assert [x["message"] for x in body["reminders"]] == ["قريب"]
    assert len(body["drafts_waiting"]) == 1
    assert body["drafts_waiting"][0]["preview"] == "رد مقترح"
    assert body["pending_contacts"] == 0
    assert "1 تذكير" in body["summary"]


def put_settings(client, identities, **over):
    body = {
        "enabled": True,
        "recipient_id": str(identities["recipient_id"]),
        "at": "07:30",
    }
    body.update(over)
    return client.put("/api/briefing/settings", json=body)


async def count_outbox(session, owner_id, status=None):
    q = "SELECT count(*) FROM public.kemet_connector_outbox WHERE owner_id = :o"
    if status:
        q += " AND status = :s"
    return (
        await session.execute(
            text(q), {"o": owner_id, "s": status}
        )
    ).scalar_one()


async def test_push_is_off_by_default_and_sends_nothing(
    db_session, db_session_factory, identities, client
):
    await seed_connector(db_session, identities)
    await db_session.commit()
    assert client.get("/api/briefing").json()["push"]["enabled"] is False
    counts = await fire_due_briefings(db_session_factory)
    assert counts == {"sent": 0, "failed": 0}


async def test_enabled_push_waits_for_the_hour_then_sends_once_a_day(
    db_session, db_session_factory, identities, client
):
    await seed_connector(db_session, identities)
    await db_session.commit()
    assert put_settings(client, identities).status_code == 200

    cairo = ZoneInfo("Africa/Cairo")
    day = datetime(2026, 12, 6, tzinfo=cairo)
    early = day.replace(hour=6, minute=0)
    due = day.replace(hour=7, minute=45)

    assert await fire_due_briefings(db_session_factory, now=early) == {
        "sent": 0, "failed": 0}
    assert await fire_due_briefings(db_session_factory, now=due) == {
        "sent": 1, "failed": 0}
    # Same day again: nothing more.
    assert await fire_due_briefings(db_session_factory, now=due) == {
        "sent": 0, "failed": 0}
    # Next day: one more.
    nxt = due + timedelta(days=1)
    assert (await fire_due_briefings(db_session_factory, now=nxt))["sent"] == 1

    async with db_session_factory() as s:
        assert await count_outbox(s, identities["owner_id"]) == 2
        assert await count_outbox(s, identities["owner_id"], "draft") == 0


async def test_revoked_recipient_is_recorded_not_retried(
    db_session, db_session_factory, identities, client
):
    await seed_connector(db_session, identities)
    await db_session.commit()
    put_settings(client, identities)
    await db_session.execute(
        text("UPDATE public.kemet_trusted_recipients SET revoked_at = now() "
             "WHERE id = :r"),
        {"r": identities["recipient_id"]},
    )
    await db_session.commit()
    due = datetime(2026, 12, 6, 8, 0, tzinfo=ZoneInfo("Africa/Cairo"))
    assert (await fire_due_briefings(db_session_factory, now=due))["failed"] == 1
    assert await fire_due_briefings(db_session_factory, now=due) == {
        "sent": 0, "failed": 0}
    assert "recipient" in client.get("/api/briefing").json()["push"]["last_error"]


async def test_enabling_needs_a_real_recipient_and_a_valid_time(
    db_session, identities, client
):
    await seed_connector(db_session, identities)
    await db_session.commit()
    assert put_settings(client, identities, recipient_id=None).status_code == 422
    assert put_settings(client, identities, at="25:00").status_code == 422
    assert put_settings(
        client, identities, recipient_id=str(uuid.uuid4())).status_code == 422
    assert put_settings(client, identities, enabled=False,
                        recipient_id=None).status_code == 200


def test_push_text_is_short_plain_arabic():
    text_ = render_text({
        "summary": build_summary(1, 2, 0),
        "reminders": [{"next_fire_local": "09:00", "message": "الدوا"}],
        "drafts_waiting": [{}, {}],
    })
    assert text_.startswith("صباح الخير")
    assert "09:00 الدوا" in text_
    assert "*" not in text_ and "#" not in text_
