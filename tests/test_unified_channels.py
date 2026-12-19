"""One conversation per person across the app, WhatsApp and Telegram.

The rules under test: a question asked on any surface is answered once, the
one answer is drafted for every channel of that person, the same question
arriving on a second surface inside the dedupe window is not answered again,
and with the switch off nothing changes.
"""

import uuid
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest
import pytest_asyncio
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import text

import app.api as api_module
from app import unified
from app.api import router as api_router
from app.brain.drafting import BrainService
from app.db import get_session
from app.security import get_current_user


TELEGRAM_CHAT = "900001"
WHATSAPP_NUMBER = "201000000000"


class ScriptedClient:
    """Returns queued answers and records every request it was given."""

    def __init__(self, *answers):
        self.answers = list(answers)
        self.calls = []

    async def complete(self, messages):
        self.calls.append(list(messages))
        if not self.answers:
            raise AssertionError("The model was called more times than expected.")
        return self.answers.pop(0)


def brain_settings(**overrides):
    values = {
        "llm_base_url": "https://api.groq.com/openai/v1",
        "llm_model": "test-model",
        "llm_api_key": "test-key",
        "llm_timeout_seconds": 5.0,
        "llm_max_tokens": 200,
        "llm_temperature": 0.2,
        "llm_extract_memory": False,
        "brain_history_turns": 8,
        "brain_memory_items": 8,
        "unified_channels": True,
        "auto_reply_chat_id": TELEGRAM_CHAT,
        "auto_reply_whatsapp_number": WHATSAPP_NUMBER,
    }
    values.update(overrides)
    return SimpleNamespace(**values)


@pytest_asyncio.fixture(loop_scope="function")
async def db_session(db_session_factory):
    async with db_session_factory() as session:
        yield session


@pytest.fixture
def owner_id():
    return uuid.uuid4()


async def seed_person(
    session,
    owner_id,
    *,
    whatsapp_window_hours: float = 24,
):
    """An owner whose Telegram chat and WhatsApp number are one person."""
    await session.execute(
        text("INSERT INTO kemet_users (id) VALUES (:id)"),
        {"id": owner_id},
    )

    channels = {}

    for provider, external in (
        ("telegram", TELEGRAM_CHAT),
        ("whatsapp", WHATSAPP_NUMBER),
    ):
        account_id = uuid.uuid4()
        recipient_id = uuid.uuid4()

        await session.execute(
            text(
                """
                INSERT INTO kemet_connector_accounts (
                    id, owner_id, provider, external_account_id,
                    display_name, credential_ref, status
                )
                VALUES (
                    :id, :owner_id, :provider, :external,
                    :provider, 'env://TEST', 'active'
                )
                """
            ),
            {
                "id": account_id,
                "owner_id": owner_id,
                "provider": provider,
                "external": external,
            },
        )

        await session.execute(
            text(
                """
                INSERT INTO kemet_trusted_recipients (
                    id, owner_id, connector_account_id, provider,
                    provider_recipient_id, display_name, verified_at,
                    person_id, service_window_expires_at
                )
                VALUES (
                    :id, :owner_id, :account_id, :provider,
                    :external, :provider, now(),
                    :person_id, :window
                )
                """
            ),
            {
                "id": recipient_id,
                "owner_id": owner_id,
                "account_id": account_id,
                "provider": provider,
                "external": external,
                "person_id": owner_id,
                "window": (
                    datetime.now(timezone.utc)
                    + timedelta(hours=whatsapp_window_hours)
                    if provider == "whatsapp"
                    else None
                ),
            },
        )

        channels[provider] = {
            "account_id": account_id,
            "recipient_id": recipient_id,
        }

    await session.commit()
    return channels


async def outbox_rows(session, owner_id):
    result = await session.execute(
        text(
            """
            SELECT provider, status, payload ->> 'text' AS body, turn_id
            FROM public.kemet_connector_outbox
            WHERE owner_id = :owner_id
            ORDER BY provider
            """
        ),
        {"owner_id": owner_id},
    )
    return [dict(row) for row in result.mappings().all()]


# ---------------------------------------------------------------------------
# Pure rules
# ---------------------------------------------------------------------------


def test_text_key_ignores_case_spacing_and_punctuation():
    assert unified.text_key("  ازاي حالك؟ ") == unified.text_key("ازاي حالك")
    assert unified.text_key("Hello,  WORLD!") == unified.text_key("hello world")
    assert unified.text_key("") == ""
    assert unified.text_key(None) == ""


def test_text_key_keeps_different_questions_apart():
    assert unified.text_key("مواعيد المذاكرة بكرة") != unified.text_key(
        "مواعيد المذاكرة النهاردة"
    )


def test_bucket_is_a_three_minute_window():
    first = datetime(2026, 12, 7, 10, 0, 10, tzinfo=timezone.utc)
    second = datetime(2026, 12, 7, 10, 2, 50, tzinfo=timezone.utc)
    third = datetime(2026, 12, 7, 10, 3, 1, tzinfo=timezone.utc)

    assert unified.bucket_for(first) == unified.bucket_for(second)
    assert unified.bucket_for(first) != unified.bucket_for(third)


def test_whatsapp_window_is_open_only_while_it_lasts():
    now = datetime(2026, 12, 7, 10, 0, tzinfo=timezone.utc)

    assert unified.whatsapp_window_open(
        {"service_window_expires_at": now + timedelta(hours=1)}, now=now
    )
    assert not unified.whatsapp_window_open(
        {"service_window_expires_at": now - timedelta(minutes=1)}, now=now
    )
    assert not unified.whatsapp_window_open({"service_window_expires_at": None}, now=now)
    assert unified.whatsapp_window_open(
        {"service_window_expires_at": (now + timedelta(hours=1)).isoformat()},
        now=now,
    )


def test_the_switch_is_off_unless_it_is_on():
    assert unified.enabled(SimpleNamespace(unified_channels=True))
    assert not unified.enabled(SimpleNamespace(unified_channels=False))
    assert not unified.enabled(SimpleNamespace())


# ---------------------------------------------------------------------------
# One answer, every surface
# ---------------------------------------------------------------------------


async def test_one_question_is_answered_once_and_drafted_for_both_channels(
    db_session,
    owner_id,
):
    channels = await seed_person(db_session, owner_id)
    client = ScriptedClient("تمام يا أحمد، هجهزلك الجدول.")
    service = BrainService(db_session, settings=brain_settings(), client=client)

    result = await service.draft_for_inbound(
        account={"id": channels["telegram"]["account_id"], "owner_id": owner_id},
        recipient_id=channels["telegram"]["recipient_id"],
        inbound_text="جهزلي جدول مذاكرة لبكرة",
        provider_message_id="tg:1",
        provider="telegram",
    )

    assert result["status"] == "drafted"
    assert len(client.calls) == 1

    drafts = {item["provider"]: item for item in result["drafts"]}
    assert set(drafts) == {"telegram", "whatsapp"}
    assert all(item["outbox_id"] for item in drafts.values())

    rows = await outbox_rows(db_session, owner_id)
    assert {row["provider"] for row in rows} == {"telegram", "whatsapp"}
    assert all(row["status"] == "approved" for row in rows)
    assert all(row["body"] == "تمام يا أحمد، هجهزلك الجدول." for row in rows)
    assert all(row["turn_id"] for row in rows)

    turn = (
        await db_session.execute(
            text(
                """
                SELECT status, reply_text, delivery_note
                FROM public.kemet_turns
                WHERE owner_id = :owner_id
                """
            ),
            {"owner_id": owner_id},
        )
    ).mappings().first()
    assert turn["status"] == "answered"
    assert turn["reply_text"] == "تمام يا أحمد، هجهزلك الجدول."


async def test_the_same_question_on_the_other_channel_is_not_answered_again(
    db_session,
    owner_id,
):
    channels = await seed_person(db_session, owner_id)
    client = ScriptedClient("أهلاً يا أحمد.")
    service = BrainService(db_session, settings=brain_settings(), client=client)

    first = await service.draft_for_inbound(
        account={"id": channels["telegram"]["account_id"], "owner_id": owner_id},
        recipient_id=channels["telegram"]["recipient_id"],
        inbound_text="انت فين؟",
        provider_message_id="tg:2",
        provider="telegram",
    )
    assert first["status"] == "drafted"

    second = await service.draft_for_inbound(
        account={"id": channels["whatsapp"]["account_id"], "owner_id": owner_id},
        recipient_id=channels["whatsapp"]["recipient_id"],
        inbound_text="انت فين؟",
        provider_message_id="wamid:2",
        provider="whatsapp",
    )

    assert second["status"] == "skipped"
    assert second["reason"] == "duplicate_turn"
    assert len(client.calls) == 1

    rows = await outbox_rows(db_session, owner_id)
    assert len(rows) == 2

    turns = (
        await db_session.execute(
            text(
                "SELECT COUNT(*) FROM public.kemet_turns "
                "WHERE owner_id = :owner_id"
            ),
            {"owner_id": owner_id},
        )
    ).scalar_one()
    assert turns == 1


async def test_whatsapp_is_skipped_when_its_window_is_closed(db_session, owner_id):
    channels = await seed_person(db_session, owner_id, whatsapp_window_hours=-1)
    client = ScriptedClient("أهلاً يا أحمد.")
    service = BrainService(db_session, settings=brain_settings(), client=client)

    result = await service.draft_for_inbound(
        account={"id": channels["telegram"]["account_id"], "owner_id": owner_id},
        recipient_id=channels["telegram"]["recipient_id"],
        inbound_text="صباح الخير",
        provider_message_id="tg:3",
        provider="telegram",
    )

    assert result["status"] == "drafted"
    assert [item["provider"] for item in result["drafts"]] == ["telegram"]
    assert [item["provider"] for item in result["skipped"]] == ["whatsapp"]

    rows = await outbox_rows(db_session, owner_id)
    assert [row["provider"] for row in rows] == ["telegram"]


async def test_with_the_switch_off_only_the_arriving_channel_is_answered(
    db_session,
    owner_id,
):
    channels = await seed_person(db_session, owner_id)
    client = ScriptedClient("أهلاً يا أحمد.")
    service = BrainService(
        db_session,
        settings=brain_settings(unified_channels=False),
        client=client,
    )

    result = await service.draft_for_inbound(
        account={"id": channels["telegram"]["account_id"], "owner_id": owner_id},
        recipient_id=channels["telegram"]["recipient_id"],
        inbound_text="اخبارك ايه",
        provider_message_id="tg:4",
        provider="telegram",
    )

    assert result["status"] == "drafted"

    rows = await outbox_rows(db_session, owner_id)
    assert [row["provider"] for row in rows] == ["telegram"]

    turns = (
        await db_session.execute(
            text("SELECT COUNT(*) FROM public.kemet_turns")
        )
    ).scalar_one()
    assert turns == 0


# ---------------------------------------------------------------------------
# The app: one thread, and asking from it
# ---------------------------------------------------------------------------


@pytest.fixture
def api_client(db_session_factory, owner_id):
    app = FastAPI()
    app.include_router(api_router)

    async def _session():
        async with db_session_factory() as session:
            yield session

    app.dependency_overrides[get_session] = _session
    app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(
        id=owner_id,
        user_id=owner_id,
    )
    return TestClient(app, raise_server_exceptions=False)


def test_the_app_shows_one_conversation_for_both_channels(
    api_client,
    db_session_factory,
    owner_id,
    monkeypatch,
):
    async def _seed():
        async with db_session_factory() as session:
            channels = await seed_person(session, owner_id)
            await session.execute(
                text(
                    """
                    INSERT INTO public.kemet_connector_outbox (
                        owner_id, connector_account_id, recipient_id, provider,
                        message_kind, payload, payload_digest, idempotency_key,
                        status, delivery_outcome
                    )
                    VALUES (
                        :owner_id, :account_id, :recipient_id, 'telegram',
                        'text', '{"text": "أهلاً"}', :digest, 'seed:1',
                        'approved', 'pending'
                    )
                    """
                ),
                {
                    "owner_id": owner_id,
                    "account_id": channels["telegram"]["account_id"],
                    "recipient_id": channels["telegram"]["recipient_id"],
                    "digest": "a" * 64,
                },
            )
            await session.commit()
            return channels

    monkeypatch.setattr(
        api_module,
        "settings",
        SimpleNamespace(unified_channels=True),
    )

    with api_client as client:
        client.portal.call(_seed)

        response = client.get("/api/conversations")
        assert response.status_code == 200

        items = response.json()["items"]
        assert len(items) == 1
        assert items[0]["unified"] is True
        assert items[0]["id"] == str(owner_id)
        assert {channel["provider"] for channel in items[0]["channels"]} == {
            "telegram",
            "whatsapp",
        }

        thread = client.get(f"/api/conversations/{owner_id}/messages")
        assert thread.status_code == 200
        assert thread.json()["unified"] is True


def test_asking_from_the_app_goes_through_one_turn(
    api_client,
    db_session_factory,
    owner_id,
    monkeypatch,
):
    async def _seed():
        async with db_session_factory() as session:
            return await seed_person(session, owner_id)

    calls = []

    class StubBrain:
        def __init__(self, session, settings=None):
            self.session = session

        async def draft_for_inbound(self, **kwargs):
            calls.append(kwargs)
            return {
                "status": "drafted",
                "reply": "أهلاً يا أحمد.",
                "drafts": [
                    {"provider": "telegram", "outbox_id": "a"},
                    {"provider": "whatsapp", "outbox_id": "b"},
                ],
                "skipped": [],
            }

    monkeypatch.setattr(api_module, "settings", SimpleNamespace(unified_channels=True))
    monkeypatch.setattr(api_module, "BrainService", StubBrain)

    with api_client as client:
        client.portal.call(_seed)

        response = client.post(
            f"/api/conversations/{owner_id}/ask",
            json={"text": "اخبارك ايه"},
        )

        assert response.status_code == 202
        body = response.json()
        assert body["status"] == "drafted"
        assert {item["provider"] for item in body["drafts"]} == {
            "telegram",
            "whatsapp",
        }

        assert len(calls) == 1
        assert calls[0]["inbound_text"] == "اخبارك ايه"

        stored = client.portal.call(_count_inbound, db_session_factory, owner_id)
        assert stored == 1


async def _count_inbound(session_factory, owner_id):
    async with session_factory() as session:
        return (
            await session.execute(
                text(
                    "SELECT COUNT(*) FROM public.kemet_inbound_messages "
                    "WHERE owner_id = :owner_id AND provider = 'app'"
                ),
                {"owner_id": owner_id},
            )
        ).scalar_one()


# ---------------------------------------------------------------------------
# The safety net: a broken unified path still answers on the arriving surface
# ---------------------------------------------------------------------------


async def test_a_broken_fan_out_still_answers_on_the_surface_it_came_from(
    db_session,
    owner_id,
    monkeypatch,
):
    channels = await seed_person(db_session, owner_id)
    client = ScriptedClient("أهلاً يا أحمد، سؤالك وصل.")
    service = BrainService(db_session, settings=brain_settings(), client=client)

    async def _boom(*args, **kwargs):
        raise RuntimeError("fan-out exploded")

    monkeypatch.setattr(unified, "channels_for_person", _boom)

    result = await service.draft_for_inbound(
        account={"id": channels["telegram"]["account_id"], "owner_id": owner_id},
        recipient_id=channels["telegram"]["recipient_id"],
        inbound_text="انت فين",
        provider_message_id="tg:9",
        provider="telegram",
    )

    assert result["status"] == "drafted"

    rows = await outbox_rows(db_session, owner_id)
    assert [row["provider"] for row in rows] == ["telegram"]
    assert rows[0]["body"] == "أهلاً يا أحمد، سؤالك وصل."


async def test_a_broken_turn_setup_still_answers_on_the_surface_it_came_from(
    db_session,
    owner_id,
    monkeypatch,
):
    channels = await seed_person(db_session, owner_id)
    client = ScriptedClient("تمام يا أحمد.")
    service = BrainService(db_session, settings=brain_settings(), client=client)

    async def _boom(*args, **kwargs):
        raise RuntimeError("turn storage unavailable")

    monkeypatch.setattr(unified, "open_or_new_turn", _boom)

    result = await service.draft_for_inbound(
        account={"id": channels["telegram"]["account_id"], "owner_id": owner_id},
        recipient_id=channels["telegram"]["recipient_id"],
        inbound_text="اخبارك ايه",
        provider_message_id="tg:10",
        provider="telegram",
    )

    assert result["status"] == "drafted"

    rows = await outbox_rows(db_session, owner_id)
    assert [row["provider"] for row in rows] == ["telegram"]


def test_the_app_still_lists_conversations_when_the_unified_read_raises(
    api_client,
    db_session_factory,
    owner_id,
    monkeypatch,
):
    async def _seed():
        async with db_session_factory() as session:
            await seed_person(session, owner_id)

    async def _boom(*args, **kwargs):
        raise RuntimeError("unified read exploded")

    monkeypatch.setattr(api_module, "_person_conversations", _boom)
    monkeypatch.setattr(
        api_module,
        "settings",
        SimpleNamespace(unified_channels=True),
    )

    with api_client as client:
        client.portal.call(_seed)

        response = client.get("/api/conversations")
        assert response.status_code == 200
        assert "items" in response.json()


# ---------------------------------------------------------------------------
# The startup link: the step that turns two channels into one person.
# Until now the tests above built that state by hand; these start where a
# real install starts, with his two channels unlinked.
# ---------------------------------------------------------------------------


async def seed_unlinked_owner(
    session,
    owner_id,
    *,
    whatsapp_external=WHATSAPP_NUMBER,
):
    """His Telegram chat and WhatsApp number exist as separate conversations."""
    await session.execute(
        text("INSERT INTO kemet_users (id) VALUES (:id)"),
        {"id": owner_id},
    )

    channels = {}

    for provider, external in (
        ("telegram", TELEGRAM_CHAT),
        ("whatsapp", whatsapp_external),
    ):
        account_id = uuid.uuid4()
        recipient_id = uuid.uuid4()

        await session.execute(
            text(
                """
                INSERT INTO kemet_connector_accounts (
                    id, owner_id, provider, external_account_id,
                    display_name, credential_ref, status
                )
                VALUES (
                    :id, :owner_id, :provider, :external,
                    :provider, 'env://TEST', 'active'
                )
                """
            ),
            {
                "id": account_id,
                "owner_id": owner_id,
                "provider": provider,
                "external": external,
            },
        )

        await session.execute(
            text(
                """
                INSERT INTO kemet_trusted_recipients (
                    id, owner_id, connector_account_id, provider,
                    provider_recipient_id, display_name, verified_at,
                    person_id, service_window_expires_at
                )
                VALUES (
                    :id, :owner_id, :account_id, :provider,
                    :external, :provider, now(),
                    NULL, :window
                )
                """
            ),
            {
                "id": recipient_id,
                "owner_id": owner_id,
                "account_id": account_id,
                "provider": provider,
                "external": external,
                "window": (
                    datetime.now(timezone.utc) + timedelta(hours=24)
                    if provider == "whatsapp"
                    else None
                ),
            },
        )

        channels[provider] = {
            "account_id": account_id,
            "recipient_id": recipient_id,
        }

    await session.commit()
    return channels


async def recipient_rows(session, owner_id):
    result = await session.execute(
        text(
            """
            SELECT id, provider, provider_recipient_id, person_id,
                   verified_at, revoked_at
            FROM public.kemet_trusted_recipients
            WHERE owner_id = :owner_id
            ORDER BY provider, provider_recipient_id
            """
        ),
        {"owner_id": owner_id},
    )
    return [dict(row) for row in result.mappings().all()]


async def test_the_startup_link_joins_his_two_channels_into_one_person(db_session):
    owner_id = uuid.uuid4()
    await seed_unlinked_owner(db_session, owner_id)

    linked = await unified.ensure_owner_channels(
        db_session,
        settings=brain_settings(),
        owner_id=owner_id,
    )
    await db_session.commit()

    assert linked == owner_id
    rows = await recipient_rows(db_session, owner_id)
    assert len(rows) == 2, rows
    assert all(row["person_id"] == owner_id for row in rows)
    assert all(row["verified_at"] is not None for row in rows)


async def test_the_startup_link_does_not_bring_back_a_channel_he_revoked(db_session):
    owner_id = uuid.uuid4()
    channels = await seed_unlinked_owner(db_session, owner_id)

    await db_session.execute(
        text(
            """
            UPDATE public.kemet_trusted_recipients
            SET revoked_at = now()
            WHERE id = :id
            """
        ),
        {"id": channels["whatsapp"]["recipient_id"]},
    )
    await db_session.commit()

    await unified.ensure_owner_channels(
        db_session,
        settings=brain_settings(),
        owner_id=owner_id,
    )
    await db_session.commit()

    rows = {row["provider"]: row for row in await recipient_rows(db_session, owner_id)}
    assert len(rows) == 2, rows
    assert rows["whatsapp"]["revoked_at"] is not None
    assert rows["whatsapp"]["person_id"] is None
    assert rows["telegram"]["person_id"] == owner_id


async def test_the_startup_link_does_not_add_a_second_row_for_the_same_number(db_session):
    """The webhook keeps the number it is given; the setting is bare digits."""
    owner_id = uuid.uuid4()
    await seed_unlinked_owner(
        db_session,
        owner_id,
        whatsapp_external="+" + WHATSAPP_NUMBER,
    )

    await unified.ensure_owner_channels(
        db_session,
        settings=brain_settings(),
        owner_id=owner_id,
    )
    await db_session.commit()

    rows = await recipient_rows(db_session, owner_id)
    whatsapp = [row for row in rows if row["provider"] == "whatsapp"]
    assert len(whatsapp) == 1, rows
    assert whatsapp[0]["person_id"] == owner_id


async def test_two_rows_for_one_number_get_one_answer(db_session):
    """A second row for the same number (the old link made one) must not send twice."""
    owner_id = uuid.uuid4()
    channels = await seed_person(db_session, owner_id)

    duplicate_id = uuid.uuid4()
    await db_session.execute(
        text(
            """
            INSERT INTO kemet_trusted_recipients (
                id, owner_id, connector_account_id, provider,
                provider_recipient_id, display_name, verified_at,
                person_id, service_window_expires_at
            )
            VALUES (
                :id, :owner_id, :account_id, 'whatsapp',
                :external, 'whatsapp', now(),
                :person_id, :window
            )
            """
        ),
        {
            "id": duplicate_id,
            "owner_id": owner_id,
            "account_id": channels["whatsapp"]["account_id"],
            "external": "+" + WHATSAPP_NUMBER,
            "person_id": owner_id,
            "window": datetime.now(timezone.utc) + timedelta(hours=24),
        },
    )
    await db_session.commit()

    client = ScriptedClient("تمام يا أحمد.")
    service = BrainService(db_session, settings=brain_settings(), client=client)
    result = await service.draft_for_inbound(
        account={"id": channels["telegram"]["account_id"], "owner_id": owner_id},
        recipient_id=channels["telegram"]["recipient_id"],
        inbound_text="جهزلي جدول مذاكرة لبكرة",
        provider_message_id="tg:dup1",
        provider="telegram",
    )

    assert result["status"] == "drafted", result
    providers = [item["provider"] for item in result["drafts"]]
    assert sorted(providers) == ["telegram", "whatsapp"], providers
    rows = await outbox_rows(db_session, owner_id)
    assert len(rows) == 2, rows


def test_the_app_shows_one_channel_per_number(
    api_client,
    db_session_factory,
    owner_id,
    monkeypatch,
):
    """Two rows for one number must not show as two channels in the app."""

    async def _seed():
        async with db_session_factory() as session:
            channels = await seed_person(session, owner_id)
            await session.execute(
                text(
                    """
                    INSERT INTO public.kemet_trusted_recipients (
                        id, owner_id, connector_account_id, provider,
                        provider_recipient_id, display_name, verified_at,
                        person_id, service_window_expires_at
                    )
                    VALUES (
                        :id, :owner_id, :account_id, 'whatsapp',
                        :external, 'whatsapp', now(),
                        :person_id, :window
                    )
                    """
                ),
                {
                    "id": uuid.uuid4(),
                    "owner_id": owner_id,
                    "account_id": channels["whatsapp"]["account_id"],
                    "external": "+" + WHATSAPP_NUMBER,
                    "person_id": owner_id,
                    "window": datetime.now(timezone.utc) + timedelta(hours=24),
                },
            )
            await session.execute(
                text(
                    """
                    INSERT INTO public.kemet_connector_outbox (
                        owner_id, connector_account_id, recipient_id, provider,
                        message_kind, payload, payload_digest, idempotency_key,
                        status, delivery_outcome
                    )
                    VALUES (
                        :owner_id, :account_id, :recipient_id, 'telegram',
                        'text', '{"text": "أهلاً"}', :digest, 'seed:dup1',
                        'approved', 'pending'
                    )
                    """
                ),
                {
                    "owner_id": owner_id,
                    "account_id": channels["telegram"]["account_id"],
                    "recipient_id": channels["telegram"]["recipient_id"],
                    "digest": "b" * 64,
                },
            )
            await session.commit()
            return channels

    monkeypatch.setattr(
        api_module,
        "settings",
        SimpleNamespace(unified_channels=True),
    )

    with api_client as client:
        client.portal.call(_seed)

        response = client.get("/api/conversations")
        assert response.status_code == 200

        items = response.json()["items"]
        assert len(items) == 1
        channels = items[0]["channels"]
        assert len(channels) == 2, channels
        assert sorted(channel["provider"] for channel in channels) == [
            "telegram",
            "whatsapp",
        ]


def test_the_app_shows_which_channel_the_reply_reached_and_why_one_was_skipped(
    api_client,
    db_session_factory,
    owner_id,
    monkeypatch,
):
    """A surface that never got the answer has to be visible where he looks.

    The fan-out skips WhatsApp outside its 24-hour window and records the
    reason on the turn. The app showed the question with no sign that one
    surface never received the answer, so a working skip looked like a fault.
    """

    async def _seed():
        async with db_session_factory() as session:
            channels = await seed_person(
                session, owner_id, whatsapp_window_hours=-1
            )
            service = BrainService(
                session,
                settings=brain_settings(),
                client=ScriptedClient("أهلاً يا أحمد."),
            )
            await service.draft_for_inbound(
                account={
                    "id": channels["telegram"]["account_id"],
                    "owner_id": owner_id,
                },
                recipient_id=channels["telegram"]["recipient_id"],
                inbound_text="صباح الخير",
                provider_message_id="tg:9",
                provider="telegram",
            )
            return channels

    monkeypatch.setattr(
        api_module,
        "settings",
        SimpleNamespace(unified_channels=True),
    )

    with api_client as client:
        client.portal.call(_seed)

        response = client.get(f"/api/conversations/{owner_id}/messages")
        assert response.status_code == 200
        body = response.json()
        assert body["unified"] is True

        turns = body["delivery"]
        assert turns, "the app is not showing the turn delivery state"
        by_provider = {
            channel["provider"]: channel for channel in turns[0]["channels"]
        }
        assert by_provider["telegram"]["status"] == "approved"
        assert by_provider["whatsapp"]["status"] == "skipped"
        assert "service window" in by_provider["whatsapp"]["reason"]
