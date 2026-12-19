"""Rings: one approval, repeats on an interval, and the ways it stops."""

import uuid
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest
import pytest_asyncio
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import text

from app import config as config_module
from app import rings_api, tts
from app.db import get_session
from app.rings import (
    MAX_REPEATS,
    RingError,
    RingRepository,
    fire_due_rings,
    validate,
)
from app.security import get_current_user

from tests.test_integration_outbox_flow import seed_connector

OGG = b"OggS" + b"0" * 64
START = datetime(2026, 12, 5, 10, 0, tzinfo=timezone.utc)


# ---------------------------------------------------------------------
# Validation, no database
# ---------------------------------------------------------------------


def test_validation_bounds():
    assert validate(message=" قوم يا أحمد ", interval_minutes=5, max_repeats=3) == (
        "قوم يا أحمد",
        5,
        3,
    )

    for message, interval, repeats in (
        ("   ", 5, 3),
        ("x" * 501, 5, 3),
        ("مرحبا", 1, 3),
        ("مرحبا", 61, 3),
        ("مرحبا", 5, 0),
        ("مرحبا", 5, MAX_REPEATS + 1),
    ):
        with pytest.raises(RingError):
            validate(message=message, interval_minutes=interval, max_repeats=repeats)


# ---------------------------------------------------------------------
# With the database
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
    }


@pytest.fixture
def data_dir(tmp_path, monkeypatch):
    monkeypatch.setattr(config_module.settings, "data_dir", str(tmp_path))
    monkeypatch.setattr(rings_api, "tts", tts)
    return str(tmp_path)


@pytest.fixture
def silent_tts(monkeypatch):
    """Speech is not installed on the test machine."""

    async def unavailable(text, voice=tts.DEFAULT_VOICE, language=tts.DEFAULT_LANGUAGE):
        raise tts.TTSUnavailable("not installed")

    monkeypatch.setattr(tts, "synthesize", unavailable)


@pytest.fixture
def speaking_tts(monkeypatch):
    async def speak(text, voice=tts.DEFAULT_VOICE, language=tts.DEFAULT_LANGUAGE):
        return OGG, "audio/ogg"

    monkeypatch.setattr(tts, "synthesize", speak)


async def start_ring(db_session, identities, *, seed=True, **kwargs):
    if seed:
        await seed_connector(db_session, identities)
    options = {
        "message": "قوم يا أحمد، إحنا مستنيينك",
        "interval_minutes": 5,
        "max_repeats": 3,
        "now": START,
    }
    options.update(kwargs)
    ring = await RingRepository(db_session).start(
        owner_id=identities["owner_id"],
        recipient_id=identities["recipient_id"],
        **options,
    )
    await db_session.commit()
    return ring


async def ring_status(db_session, ring_id):
    return (
        await db_session.execute(
            text("SELECT status, sent_count, last_error FROM kemet_rings WHERE id = :id"),
            {"id": ring_id},
        )
    ).mappings().one()


async def drafts(db_session, identities):
    rows = (
        await db_session.execute(
            text(
                "SELECT message_kind, status, payload FROM kemet_connector_outbox "
                "WHERE owner_id = :owner_id ORDER BY created_at"
            ),
            {"owner_id": identities["owner_id"]},
        )
    ).mappings().all()
    return [dict(row) for row in rows]


async def test_one_approval_covers_every_repeat(
    db_session, db_session_factory, identities, data_dir, silent_tts
):
    ring = await start_ring(db_session, identities, max_repeats=2)

    first = await fire_due_rings(
        db_session_factory, now=START, data_dir=data_dir
    )
    assert first["repeated"] == 1

    rows = await drafts(db_session, identities)
    assert len(rows) == 1
    # Created and approved in one step: the ring is the approval.
    assert rows[0]["status"] == "approved"
    assert rows[0]["payload"]["text"] == "قوم يا أحمد، إحنا مستنيينك"

    # Nothing happens before the interval is up.
    early = await fire_due_rings(
        db_session_factory, now=START + timedelta(minutes=4), data_dir=data_dir
    )
    assert early["repeated"] == 0
    assert len(await drafts(db_session, identities)) == 1

    second = await fire_due_rings(
        db_session_factory, now=START + timedelta(minutes=5), data_dir=data_dir
    )
    assert second["repeated"] == 1
    assert len(await drafts(db_session, identities)) == 2

    status = await ring_status(db_session, ring["id"])
    assert status["status"] == "exhausted" and status["sent_count"] == 2


async def test_the_cap_stops_it(
    db_session, db_session_factory, identities, data_dir, silent_tts
):
    ring = await start_ring(db_session, identities, max_repeats=1)

    await fire_due_rings(db_session_factory, now=START, data_dir=data_dir)
    after = await fire_due_rings(
        db_session_factory, now=START + timedelta(hours=2), data_dir=data_dir
    )

    assert after["repeated"] == 0
    assert len(await drafts(db_session, identities)) == 1
    assert (await ring_status(db_session, ring["id"]))["status"] == "exhausted"


async def test_a_reply_stops_the_ring(
    db_session, db_session_factory, identities, data_dir, silent_tts
):
    ring = await start_ring(db_session, identities, max_repeats=5)
    await fire_due_rings(db_session_factory, now=START, data_dir=data_dir)

    await db_session.execute(
        text(
            """
            INSERT INTO kemet_inbound_messages
                (owner_id, connector_account_id, recipient_id, provider,
                 provider_message_id, message_kind, body, created_at)
            VALUES
                (:owner_id, :account_id, :recipient_id, 'whatsapp',
                 'wamid.REPLY', 'text', 'أنا صاحي', :at)
            """
        ),
        {
            "owner_id": identities["owner_id"],
            "account_id": identities["account_id"],
            "recipient_id": identities["recipient_id"],
            "at": START + timedelta(minutes=2),
        },
    )
    await db_session.commit()

    stopped = await fire_due_rings(
        db_session_factory, now=START + timedelta(minutes=5), data_dir=data_dir
    )

    assert stopped["answered"] == 1
    assert len(await drafts(db_session, identities)) == 1
    assert (await ring_status(db_session, ring["id"]))["status"] == "answered"


async def test_a_telegram_reply_stops_the_ring(
    db_session, db_session_factory, identities, data_dir, silent_tts
):
    await seed_connector(
        db_session,
        identities,
        provider="telegram",
        provider_recipient_id="555",
    )
    ring = await start_ring(db_session, identities, seed=False, max_repeats=5)

    await db_session.execute(
        text(
            """
            INSERT INTO kemet_delivery_events
                (connector_account_id, owner_id, provider, source_event_id,
                 event_digest, event_type, payload, occurred_at)
            VALUES
                (:account_id, :owner_id, 'telegram', 'upd-1', :digest,
                 'inbound_message',
                 CAST(:payload AS jsonb), :at)
            """
        ),
        {
            "account_id": identities["account_id"],
            "owner_id": identities["owner_id"],
            "digest": "a" * 64,
            "payload": '{"message": {"chat_id": "555", "text": "hi"}}',
            "at": START + timedelta(minutes=1),
        },
    )
    await db_session.commit()

    stopped = await fire_due_rings(
        db_session_factory, now=START + timedelta(minutes=5), data_dir=data_dir
    )

    assert stopped["answered"] == 1
    assert (await ring_status(db_session, ring["id"]))["status"] == "answered"


async def test_cancel_stops_it(
    db_session, db_session_factory, identities, data_dir, silent_tts
):
    ring = await start_ring(db_session, identities, max_repeats=5)

    cancelled = await RingRepository(db_session).cancel(
        owner_id=identities["owner_id"], ring_id=ring["id"]
    )
    await db_session.commit()
    assert cancelled["status"] == "cancelled"

    fired = await fire_due_rings(db_session_factory, now=START, data_dir=data_dir)
    assert fired["repeated"] == 0
    assert await drafts(db_session, identities) == []


async def test_a_spoken_ring_is_a_voice_note_and_the_audio_is_reused(
    db_session, db_session_factory, identities, data_dir, speaking_tts
):
    ring = await start_ring(db_session, identities, max_repeats=2)

    await fire_due_rings(db_session_factory, now=START, data_dir=data_dir)
    await fire_due_rings(
        db_session_factory, now=START + timedelta(minutes=5), data_dir=data_dir
    )

    rows = await drafts(db_session, identities)
    assert [row["message_kind"] for row in rows] == ["voice", "voice"]
    assert rows[0]["payload"]["media_id"] == rows[1]["payload"]["media_id"]

    media_count = (
        await db_session.execute(
            text("SELECT count(*) FROM kemet_media_files WHERE owner_id = :o"),
            {"o": identities["owner_id"]},
        )
    ).scalar()
    assert media_count == 1

    stored = (
        await db_session.execute(
            text("SELECT media_id FROM kemet_rings WHERE id = :id"),
            {"id": ring["id"]},
        )
    ).scalar()
    assert stored is not None


async def test_without_speech_the_repeat_goes_out_as_text(
    db_session, db_session_factory, identities, data_dir, silent_tts
):
    await start_ring(db_session, identities, max_repeats=1)

    await fire_due_rings(db_session_factory, now=START, data_dir=data_dir)

    rows = await drafts(db_session, identities)
    assert len(rows) == 1
    assert rows[0]["message_kind"] == "text"
    assert rows[0]["payload"]["text"]


async def test_one_ring_per_person_and_no_ring_outside_the_window(
    db_session, identities, data_dir, silent_tts
):
    await start_ring(db_session, identities, max_repeats=2)

    with pytest.raises(RingError):
        await RingRepository(db_session).start(
            owner_id=identities["owner_id"],
            recipient_id=identities["recipient_id"],
            message="تاني",
            interval_minutes=5,
            max_repeats=2,
            now=START,
        )

    await db_session.execute(
        text(
            "UPDATE kemet_trusted_recipients "
            "SET service_window_expires_at = :t WHERE id = :id"
        ),
        {
            "t": START - timedelta(hours=1),
            "id": identities["recipient_id"],
        },
    )
    await db_session.execute(
        text("UPDATE kemet_rings SET status = 'cancelled' WHERE recipient_id = :id"),
        {"id": identities["recipient_id"]},
    )
    await db_session.commit()

    with pytest.raises(RingError) as info:
        await RingRepository(db_session).start(
            owner_id=identities["owner_id"],
            recipient_id=identities["recipient_id"],
            message="بعد كده",
            interval_minutes=5,
            max_repeats=2,
            now=START,
        )
    assert "24" in str(info.value)


# ---------------------------------------------------------------------
# HTTP
# ---------------------------------------------------------------------


@pytest.fixture
def client(db_session_factory, identities):
    app = FastAPI()
    app.include_router(rings_api.router)

    async def _session():
        async with db_session_factory() as session:
            yield session

    app.dependency_overrides[get_session] = _session
    app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(
        id=identities["owner_id"], user_id=identities["owner_id"]
    )
    return TestClient(app, raise_server_exceptions=False)


async def test_api_start_then_cancel(db_session, identities, client, data_dir):
    await seed_connector(db_session, identities)
    await db_session.commit()

    started = client.post(
        "/api/rings",
        json={
            "recipient_id": str(identities["recipient_id"]),
            "message": "قوم",
            "interval_minutes": 5,
            "max_repeats": 3,
        },
    )
    assert started.status_code == 201, started.text
    body = started.json()
    assert body["status"] == "active" and body["max_repeats"] == 3

    listed = client.get("/api/rings").json()
    assert listed["count"] == 1

    second = client.post(
        "/api/rings",
        json={
            "recipient_id": str(identities["recipient_id"]),
            "message": "تاني",
            "interval_minutes": 5,
            "max_repeats": 3,
        },
    )
    assert second.status_code == 422

    bad = client.post(
        "/api/rings",
        json={
            "recipient_id": str(identities["recipient_id"]),
            "message": "x",
            "interval_minutes": 1,
            "max_repeats": 3,
        },
    )
    assert bad.status_code == 422

    stopped = client.post(f"/api/rings/{body['id']}/cancel")
    assert stopped.status_code == 200
    assert stopped.json()["status"] == "cancelled"
    assert client.get("/api/rings").json()["count"] == 0
