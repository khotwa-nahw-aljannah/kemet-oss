"""Reminders: schedule math (no database) and the firing loop."""

import uuid
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest
import pytest_asyncio
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.db import get_session
from app.reminders import (
    ReminderError,
    ReminderRepository,
    fire_due_reminders,
    next_occurrence,
)
from app.reminders_api import router as reminders_router
from app.security import get_current_user

from tests.test_integration_outbox_flow import seed_connector

UTC = timezone.utc


def utc(*args):
    return datetime(*args, tzinfo=UTC)


# ---------------------------------------------------------------------
# Schedule math, no database
# ---------------------------------------------------------------------


def test_once_in_the_future_fires_at_cairo_wall_clock_time():
    # 09:00 in Cairo in December is UTC+2.
    nxt = next_occurrence(
        kind="once",
        anchor_local=datetime(2026, 12, 6, 9, 0),
        timezone_name="Africa/Cairo",
        interval_minutes=None,
        after=utc(2026, 12, 5, 10, 0),
    )
    assert nxt == utc(2026, 12, 6, 7, 0)


def test_once_in_the_past_has_no_next_fire():
    assert (
        next_occurrence(
            kind="once",
            anchor_local=datetime(2026, 12, 1, 9, 0),
            timezone_name="Africa/Cairo",
            interval_minutes=None,
            after=utc(2026, 12, 5, 10, 0),
        )
        is None
    )


def test_cairo_offset_is_plus_two_in_winter_and_plus_three_in_summer():
    # Egypt has used daylight saving time again since 2023, so the offset is
    # not fixed. The wall-clock time stays put, the UTC time moves.
    winter = next_occurrence(
        kind="daily",
        anchor_local=datetime(2026, 1, 1, 9, 0),
        timezone_name="Africa/Cairo",
        interval_minutes=None,
        after=utc(2026, 1, 15, 12, 0),
    )
    summer = next_occurrence(
        kind="daily",
        anchor_local=datetime(2026, 1, 1, 9, 0),
        timezone_name="Africa/Cairo",
        interval_minutes=None,
        after=utc(2026, 7, 15, 12, 0),
    )
    assert winter == utc(2026, 1, 16, 7, 0)
    assert summer == utc(2026, 7, 16, 6, 0)


def test_daily_keeps_nine_oclock_across_the_dst_start():
    # Egypt's DST starts on the last Friday of April: 2026-04-24, 00:00.
    anchor = datetime(2026, 4, 1, 9, 0)
    day_before = next_occurrence(
        kind="daily",
        anchor_local=anchor,
        timezone_name="Africa/Cairo",
        interval_minutes=None,
        after=utc(2026, 4, 23, 6, 0),
    )
    dst_day = next_occurrence(
        kind="daily",
        anchor_local=anchor,
        timezone_name="Africa/Cairo",
        interval_minutes=None,
        after=day_before,
    )
    assert day_before == utc(2026, 4, 23, 7, 0)  # 09:00 at UTC+2
    assert dst_day == utc(2026, 4, 24, 6, 0)  # 09:00 at UTC+3, 23h later


def test_daily_next_is_strictly_after_now():
    exactly = utc(2026, 12, 6, 7, 0)
    nxt = next_occurrence(
        kind="daily",
        anchor_local=datetime(2026, 12, 6, 9, 0),
        timezone_name="Africa/Cairo",
        interval_minutes=None,
        after=exactly,
    )
    assert nxt == utc(2026, 12, 7, 7, 0)


def test_weekly_keeps_the_weekday():
    # 2026-12-06 is a Sunday.
    nxt = next_occurrence(
        kind="weekly",
        anchor_local=datetime(2026, 12, 6, 9, 0),
        timezone_name="Africa/Cairo",
        interval_minutes=None,
        after=utc(2026, 12, 6, 8, 0),
    )
    assert nxt == utc(2026, 12, 13, 7, 0)
    assert nxt.weekday() == 6


def test_interval_stays_on_its_grid_and_skips_missed_fires():
    anchor = datetime(2026, 12, 5, 12, 0)  # 10:00 UTC
    nxt = next_occurrence(
        kind="interval",
        anchor_local=anchor,
        timezone_name="Africa/Cairo",
        interval_minutes=60,
        after=utc(2026, 12, 5, 15, 30),  # many fires missed
    )
    assert nxt == utc(2026, 12, 5, 16, 0)


def test_unknown_timezone_and_short_interval_are_rejected():
    with pytest.raises(ReminderError):
        next_occurrence(
            kind="once",
            anchor_local=datetime(2026, 12, 6, 9, 0),
            timezone_name="Mars/Base",
            interval_minutes=None,
            after=utc(2026, 12, 5),
        )
    with pytest.raises(ReminderError):
        next_occurrence(
            kind="interval",
            anchor_local=datetime(2026, 12, 6, 9, 0),
            timezone_name="Africa/Cairo",
            interval_minutes=1,
            after=utc(2026, 12, 5),
        )


# ---------------------------------------------------------------------
# Firing loop, with the database
# ---------------------------------------------------------------------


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


async def make_reminder(session, identities, **kwargs):
    await seed_connector(session, identities)
    recipient = {
        "id": identities["recipient_id"],
        "connector_account_id": identities["account_id"],
        "provider": "whatsapp",
    }
    values = dict(
        owner_id=identities["owner_id"],
        recipient=recipient,
        message="ذاكر فيزياء",
        anchor_local=datetime(2026, 12, 6, 9, 0),
        kind="daily",
        now=utc(2026, 12, 5, 10, 0),
    )
    values.update(kwargs)
    row = await ReminderRepository(session).create(**values)
    await session.commit()
    return row


async def drafts(session, identities):
    result = await session.execute(
        text(
            "SELECT payload, status FROM kemet_connector_outbox "
            "WHERE owner_id = :o ORDER BY created_at"
        ),
        {"o": identities["owner_id"]},
    )
    return [dict(r) for r in result.mappings().all()]


async def test_nothing_fires_before_the_time(
    db_session, db_session_factory, identities
):
    await make_reminder(db_session, identities)

    counts = await fire_due_reminders(
        db_session_factory, now=utc(2026, 12, 6, 6, 59)
    )

    assert counts["fired"] == 0
    assert await drafts(db_session, identities) == []


async def test_due_reminder_becomes_one_draft_and_advances(
    db_session, db_session_factory, identities
):
    row = await make_reminder(db_session, identities)

    counts = await fire_due_reminders(
        db_session_factory, now=utc(2026, 12, 6, 7, 0, 5)
    )

    assert counts["fired"] == 1
    items = await drafts(db_session, identities)
    assert len(items) == 1
    assert "ذاكر فيزياء" in items[0]["payload"]["text"]
    # A draft only: nothing is approved or sent.
    assert items[0]["status"] not in ("sent", "approved", "sending")

    refreshed = await ReminderRepository(db_session).get(
        owner_id=identities["owner_id"], reminder_id=row["id"]
    )
    assert refreshed["next_fire_at"] == utc(2026, 12, 7, 7, 0)
    assert refreshed["fire_count"] == 1


async def test_running_twice_never_double_fires(
    db_session, db_session_factory, identities
):
    await make_reminder(db_session, identities)
    now = utc(2026, 12, 6, 7, 0, 5)

    first = await fire_due_reminders(db_session_factory, now=now)
    second = await fire_due_reminders(db_session_factory, now=now)

    assert first["fired"] == 1
    assert second["fired"] == 0
    assert len(await drafts(db_session, identities)) == 1


async def test_a_replayed_fire_is_stopped_by_the_idempotency_key(
    db_session, db_session_factory, identities
):
    row = await make_reminder(db_session, identities)
    now = utc(2026, 12, 6, 7, 0, 5)
    await fire_due_reminders(db_session_factory, now=now)

    # Simulate a crash that lost the schedule update: rewind the row.
    await db_session.execute(
        text(
            "UPDATE kemet_reminders SET next_fire_at = :t, fire_count = 0 "
            "WHERE id = :id"
        ),
        {"t": utc(2026, 12, 6, 7, 0), "id": row["id"]},
    )
    await db_session.commit()

    await fire_due_reminders(db_session_factory, now=now)

    assert len(await drafts(db_session, identities)) == 1


async def test_a_long_outage_fires_once_and_skips_the_backlog(
    db_session, db_session_factory, identities
):
    row = await make_reminder(
        db_session,
        identities,
        kind="interval",
        interval_minutes=60,
        anchor_local=datetime(2026, 12, 6, 9, 0),
    )

    # Worker comes back two days late: 48+ missed hourly fires.
    counts = await fire_due_reminders(
        db_session_factory, now=utc(2026, 12, 8, 7, 30)
    )

    assert counts["fired"] == 1
    assert len(await drafts(db_session, identities)) == 1
    refreshed = await ReminderRepository(db_session).get(
        owner_id=identities["owner_id"], reminder_id=row["id"]
    )
    assert refreshed["next_fire_at"] == utc(2026, 12, 8, 8, 0)


async def test_once_reminder_completes_after_firing(
    db_session, db_session_factory, identities
):
    row = await make_reminder(db_session, identities, kind="once")

    counts = await fire_due_reminders(
        db_session_factory, now=utc(2026, 12, 6, 7, 1)
    )
    again = await fire_due_reminders(
        db_session_factory, now=utc(2026, 12, 7, 7, 1)
    )

    assert counts["fired"] == 1 and counts["completed"] == 1
    assert again["fired"] == 0
    refreshed = await ReminderRepository(db_session).get(
        owner_id=identities["owner_id"], reminder_id=row["id"]
    )
    assert refreshed["enabled"] is False and refreshed["next_fire_at"] is None


async def test_paused_reminder_does_not_fire_and_resume_skips_the_gap(
    db_session, db_session_factory, identities
):
    row = await make_reminder(db_session, identities)
    repo = ReminderRepository(db_session)

    await repo.update(
        owner_id=identities["owner_id"],
        reminder_id=row["id"],
        changes={"enabled": False},
        now=utc(2026, 12, 5, 11, 0),
    )
    await db_session.commit()

    counts = await fire_due_reminders(
        db_session_factory, now=utc(2026, 12, 6, 8, 0)
    )
    assert counts["fired"] == 0

    resumed = await repo.update(
        owner_id=identities["owner_id"],
        reminder_id=row["id"],
        changes={"enabled": True},
        now=utc(2026, 12, 9, 12, 0),
    )
    assert resumed["next_fire_at"] == utc(2026, 12, 10, 7, 0)


async def test_a_revoked_recipient_is_recorded_and_does_not_retry_forever(
    db_session, db_session_factory, identities
):
    row = await make_reminder(db_session, identities)
    await db_session.execute(
        text(
            "UPDATE kemet_trusted_recipients SET revoked_at = now() "
            "WHERE id = :id"
        ),
        {"id": identities["recipient_id"]},
    )
    await db_session.commit()

    counts = await fire_due_reminders(
        db_session_factory, now=utc(2026, 12, 6, 7, 1)
    )

    assert counts["failed"] == 1
    refreshed = await ReminderRepository(db_session).get(
        owner_id=identities["owner_id"], reminder_id=row["id"]
    )
    assert refreshed["last_error"]
    assert refreshed["next_fire_at"] == utc(2026, 12, 7, 7, 0)
    assert await drafts(db_session, identities) == []


# ---------------------------------------------------------------------
# API
# ---------------------------------------------------------------------


@pytest.fixture
def client(db_session_factory, identities):
    app = FastAPI()
    app.include_router(reminders_router)

    async def _session():
        async with db_session_factory() as session:
            yield session

    app.dependency_overrides[get_session] = _session
    app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(
        id=identities["owner_id"],
        user_id=identities["owner_id"],
    )
    return TestClient(app, raise_server_exceptions=False)


async def test_api_add_list_pause_edit_delete(
    db_session, identities, client
):
    await seed_connector(db_session, identities)
    await db_session.commit()

    future = (datetime.now() + timedelta(days=2)).replace(
        hour=9, minute=0, second=0, microsecond=0
    )

    created = client.post(
        "/api/reminders",
        json={
            "recipient_id": str(identities["recipient_id"]),
            "message": "خد الدوا",
            "at": future.strftime("%Y-%m-%dT%H:%M"),
            "recurrence": "daily",
        },
    )
    assert created.status_code == 201, created.text
    body = created.json()
    assert body["timezone"] == "Africa/Cairo"
    assert body["next_fire_local"].endswith("09:00")
    rid = body["id"]

    assert client.get("/api/reminders").json()["count"] == 1

    paused = client.patch(f"/api/reminders/{rid}", json={"enabled": False})
    assert paused.status_code == 200 and paused.json()["paused"] is True

    edited = client.patch(
        f"/api/reminders/{rid}",
        json={"message": "خد الدوا بعد الأكل", "enabled": True},
    )
    assert edited.json()["message"] == "خد الدوا بعد الأكل"
    assert edited.json()["enabled"] is True

    assert client.delete(f"/api/reminders/{rid}").json() == {"deleted": True}
    assert client.get("/api/reminders").json()["count"] == 0
    assert client.delete(f"/api/reminders/{rid}").status_code == 404


async def test_api_rejects_a_past_time_and_a_stranger_recipient(
    db_session, identities, client
):
    await seed_connector(db_session, identities)
    await db_session.commit()

    past = client.post(
        "/api/reminders",
        json={
            "recipient_id": str(identities["recipient_id"]),
            "message": "x",
            "at": "2020-01-01T09:00",
            "recurrence": "once",
        },
    )
    assert past.status_code == 422

    stranger = client.post(
        "/api/reminders",
        json={
            "recipient_id": str(uuid.uuid4()),
            "message": "x",
            "at": "2099-01-01T09:00",
        },
    )
    assert stranger.status_code == 404
