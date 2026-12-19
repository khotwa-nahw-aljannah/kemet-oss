"""The app as the third surface of the unified conversation.

The rules under test: one person has one thread, the same answer is written
into the app exactly once per turn, the delivery note says which surface got
it, WhatsApp is skipped outside its 24-hour window, and one approval covers
the whole turn without dropping the payload-digest gate on channel drafts.
"""

import uuid
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest
import pytest_asyncio
from sqlalchemy import text

from app import unified
from app.brain.drafting import BrainService


TELEGRAM_CHAT = "900001"
WHATSAPP_NUMBER = "201000000000"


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
        "unified_app_owners": "",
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
    person_id=None,
    whatsapp_window_hours: float = 24,
    revoke_telegram: bool = False,
    suffix: str = "",
):
    """An owner with a Telegram chat and a WhatsApp number as one person."""
    person = person_id or owner_id
    await session.execute(
        text("INSERT INTO kemet_users (id) VALUES (:id)"), {"id": owner_id}
    )

    channels = {}
    for provider, external in (
        ("telegram", TELEGRAM_CHAT + suffix),
        ("whatsapp", WHATSAPP_NUMBER + suffix),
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
                VALUES (:id, :owner_id, :provider, :external,
                        :provider, 'env://TEST', 'active')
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
                    person_id, service_window_expires_at, revoked_at
                )
                VALUES (:id, :owner_id, :account_id, :provider,
                        :external, :provider, now(), :person_id, :window, :revoked)
                """
            ),
            {
                "id": recipient_id,
                "owner_id": owner_id,
                "account_id": account_id,
                "provider": provider,
                "external": external,
                "person_id": person,
                "window": (
                    datetime.now(timezone.utc)
                    + timedelta(hours=whatsapp_window_hours)
                    if provider == "whatsapp"
                    else None
                ),
                "revoked": (
                    datetime.now(timezone.utc)
                    if provider == "telegram" and revoke_telegram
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


async def app_rows(session, owner_id):
    result = await session.execute(
        text(
            """
            SELECT id, conversation_id, direction, body, status, turn_id
            FROM kemet_app_messages
            WHERE owner_id = :owner_id
            ORDER BY created_at
            """
        ),
        {"owner_id": owner_id},
    )
    return [dict(row) for row in result.mappings().all()]


# ---------------------------------------------------------------------------
# 1-2: which surfaces a person has
# ---------------------------------------------------------------------------


@pytest.mark.asyncio(loop_scope="function")
async def test_the_app_comes_first_then_the_persons_channels(db_session, owner_id):
    await seed_person(db_session, owner_id)

    surfaces = await unified.surfaces_for_person(
        db_session, owner_id=owner_id, person_id=owner_id
    )

    assert [surface["provider"] for surface in surfaces] == [
        "app",
        "telegram",
        "whatsapp",
    ]
    assert surfaces[0]["id"] is None


@pytest.mark.asyncio(loop_scope="function")
async def test_a_revoked_channel_is_not_a_surface_but_the_app_stays(
    db_session, owner_id
):
    await seed_person(db_session, owner_id, revoke_telegram=True)

    surfaces = await unified.surfaces_for_person(
        db_session, owner_id=owner_id, person_id=owner_id
    )

    assert [surface["provider"] for surface in surfaces] == ["app", "whatsapp"]


# ---------------------------------------------------------------------------
# 3-6: the app thread
# ---------------------------------------------------------------------------


@pytest.mark.asyncio(loop_scope="function")
async def test_one_answer_is_written_into_the_app_thread(db_session, owner_id):
    await seed_person(db_session, owner_id)
    turn_id = uuid.uuid4()

    written = await unified.write_app_reply(
        db_session,
        owner_id=owner_id,
        person_id=owner_id,
        turn_id=turn_id,
        body="الرد الواحد",
        status="approved",
    )
    await db_session.commit()

    rows = await app_rows(db_session, owner_id)
    assert written["status"] == "written"
    assert len(rows) == 1
    assert rows[0]["direction"] == "outbound"
    assert rows[0]["body"] == "الرد الواحد"
    assert rows[0]["status"] == "approved"
    assert rows[0]["turn_id"] == turn_id


@pytest.mark.asyncio(loop_scope="function")
async def test_a_retried_fan_out_does_not_write_the_reply_twice(
    db_session, owner_id
):
    await seed_person(db_session, owner_id)
    turn_id = uuid.uuid4()

    first = await unified.write_app_reply(
        db_session,
        owner_id=owner_id,
        person_id=owner_id,
        turn_id=turn_id,
        body="الرد الواحد",
        status="approved",
    )
    second = await unified.write_app_reply(
        db_session,
        owner_id=owner_id,
        person_id=owner_id,
        turn_id=turn_id,
        body="الرد الواحد",
        status="approved",
    )
    await db_session.commit()

    assert first["status"] == "written"
    assert second["status"] == "already_written"
    assert first["message_id"] == second["message_id"]
    assert len(await app_rows(db_session, owner_id)) == 1


@pytest.mark.asyncio(loop_scope="function")
async def test_a_draft_stays_a_draft_until_it_is_approved(db_session, owner_id):
    await seed_person(db_session, owner_id)

    await unified.write_app_reply(
        db_session,
        owner_id=owner_id,
        person_id=owner_id,
        turn_id=uuid.uuid4(),
        body="مسودة",
        status="draft",
    )
    await db_session.commit()

    rows = await app_rows(db_session, owner_id)
    assert rows[0]["status"] == "draft"


@pytest.mark.asyncio(loop_scope="function")
async def test_the_oldest_conversation_becomes_the_persons_thread(
    db_session, owner_id
):
    await seed_person(db_session, owner_id)
    older = uuid.uuid4()
    newer = uuid.uuid4()
    for conversation_id, title in ((older, "قديمة"), (newer, "جديدة")):
        await db_session.execute(
            text(
                """
                INSERT INTO kemet_app_conversations (id, owner_id, title, created_at)
                VALUES (:id, :owner_id, :title, now())
                """
            ),
            {"id": conversation_id, "owner_id": owner_id, "title": title},
        )
    await db_session.commit()

    chosen = await unified.conversation_for_person(
        db_session, owner_id=owner_id, person_id=owner_id
    )
    again = await unified.conversation_for_person(
        db_session, owner_id=owner_id, person_id=owner_id
    )

    assert chosen == older
    assert again == older


# ---------------------------------------------------------------------------
# 7-9: the delivery note and the one approval
# ---------------------------------------------------------------------------


@pytest.mark.asyncio(loop_scope="function")
async def test_the_delivery_line_names_the_three_surfaces(db_session, owner_id):
    note = unified.note_from_delivery(
        {
            "drafts": [
                {"provider": "telegram", "outbox_id": "o1"},
                {"provider": "whatsapp", "outbox_id": "o2"},
            ],
            "skipped": [],
        },
        app_status="approved",
    )

    assert unified.delivery_line(note) == "اتسلّم على: التطبيق · تيليجرام · واتساب"


@pytest.mark.asyncio(loop_scope="function")
async def test_whatsapp_outside_its_window_is_shown_as_waiting(db_session, owner_id):
    note = unified.note_from_delivery(
        {
            "drafts": [{"provider": "telegram", "outbox_id": "o1"}],
            "skipped": [{"provider": "whatsapp", "reason": "النافذة مقفولة"}],
        },
        app_status="written",
    )

    line = unified.delivery_line(note)
    assert "واتساب (مستني رسالة منك)" in line
    assert line.startswith("اتسلّم على: التطبيق · تيليجرام")


@pytest.mark.asyncio(loop_scope="function")
async def test_one_approval_covers_the_turn_and_keeps_the_digest_gate(
    db_session, owner_id
):
    person_id = uuid.uuid4()
    channels = await seed_person(db_session, owner_id, person_id=person_id)
    turn_id = uuid.uuid4()

    brain = BrainService(
        db_session, settings=brain_settings(unified_app_owners=str(owner_id))
    )
    delivery = await brain._deliver_unified(
        owner_id=owner_id,
        connector_account_id=channels["telegram"]["account_id"],
        recipient_id=channels["telegram"]["recipient_id"],
        provider="telegram",
        text_body="إيه الفرق بين القائمة والقاموس؟",
        idempotency_key="turn-test",
        turn_id=str(turn_id),
    )
    await db_session.commit()

    # A person who is not the owner keeps a draft, so nothing went out yet.
    rows = await app_rows(db_session, owner_id)
    assert rows and rows[0]["status"] == "draft"

    approved = await unified.approve_turn(
        db_session, owner_id=owner_id, turn_id=turn_id
    )
    await db_session.commit()

    assert approved["approved_app"] == 1
    providers = {item["provider"] for item in approved["pending_channels"]}
    assert providers == {"telegram", "whatsapp"}
    assert all(item["payload_digest"] for item in approved["pending_channels"])
    assert [row["status"] for row in await app_rows(db_session, owner_id)] == [
        "approved"
    ]


# ---------------------------------------------------------------------------
# 10-11: fan-out through the brain, and isolation between people
# ---------------------------------------------------------------------------


@pytest.mark.asyncio(loop_scope="function")
async def test_the_fan_out_writes_the_app_reply_and_skips_a_closed_window(
    db_session, owner_id
):
    channels = await seed_person(
        db_session, owner_id, whatsapp_window_hours=-1
    )
    turn_id = uuid.uuid4()

    brain = BrainService(
        db_session, settings=brain_settings(unified_app_owners=str(owner_id))
    )
    delivery = await brain._deliver_unified(
        owner_id=owner_id,
        connector_account_id=channels["telegram"]["account_id"],
        recipient_id=channels["telegram"]["recipient_id"],
        provider="telegram",
        text_body="سؤال واحد",
        idempotency_key="turn-closed",
        turn_id=str(turn_id),
    )
    await db_session.commit()

    assert delivery["app"]["status"] == "written"
    assert delivery["delivery_note"]["whatsapp"] == "window_closed"
    assert "مستني رسالة منك" in delivery["delivery_line"]
    assert len(await app_rows(db_session, owner_id)) == 1


@pytest.mark.asyncio(loop_scope="function")
async def test_two_people_with_the_same_words_keep_separate_threads(
    db_session, owner_id
):
    other_owner = uuid.uuid4()
    first_person = uuid.uuid4()
    second_person = uuid.uuid4()

    await seed_person(db_session, owner_id, person_id=first_person)
    await seed_person(db_session, other_owner, person_id=second_person, suffix="9")

    await unified.write_app_reply(
        db_session,
        owner_id=owner_id,
        person_id=first_person,
        turn_id=uuid.uuid4(),
        body="نفس الكلام",
        status="approved",
    )
    await unified.write_app_reply(
        db_session,
        owner_id=other_owner,
        person_id=second_person,
        turn_id=uuid.uuid4(),
        body="نفس الكلام",
        status="approved",
    )
    await db_session.commit()

    first_rows = await app_rows(db_session, owner_id)
    second_rows = await app_rows(db_session, other_owner)
    assert len(first_rows) == 1 and len(second_rows) == 1
    assert first_rows[0]["conversation_id"] != second_rows[0]["conversation_id"]


# ---------------------------------------------------------------------------
# 12-13: the app surface opens one owner at a time
# ---------------------------------------------------------------------------


def test_the_app_surface_is_closed_when_no_owner_is_listed():
    settings = brain_settings(unified_app_owners="")

    assert unified.app_surface_enabled(settings, uuid.uuid4()) is False


def test_only_a_listed_owner_gets_the_app_surface():
    owner = uuid.uuid4()
    other = uuid.uuid4()
    settings = brain_settings(unified_app_owners=f"{owner}")

    assert unified.app_surface_enabled(settings, owner) is True
    assert unified.app_surface_enabled(settings, other) is False
    assert unified.app_surface_enabled(brain_settings(unified_app_owners="*"), other)


@pytest.mark.asyncio(loop_scope="function")
async def test_an_unlisted_owner_gets_no_app_reply_from_the_fan_out(
    db_session, owner_id
):
    channels = await seed_person(db_session, owner_id)
    brain = BrainService(db_session, settings=brain_settings())

    delivery = await brain._deliver_unified(
        owner_id=owner_id,
        connector_account_id=channels["telegram"]["account_id"],
        recipient_id=channels["telegram"]["recipient_id"],
        provider="telegram",
        text_body="سؤال من غير قائمة",
        idempotency_key="turn-unlisted",
        turn_id=str(uuid.uuid4()),
    )
    await db_session.commit()

    assert delivery["app"] is None
    assert await app_rows(db_session, owner_id) == []


@pytest.mark.asyncio(loop_scope="function")
async def test_the_delivery_note_is_stored_on_the_app_message(db_session, owner_id):
    """The app shows the line under the reply, so the note lives on the message."""
    channels = await seed_person(
        db_session, owner_id, whatsapp_window_hours=-1
    )
    brain = BrainService(
        db_session, settings=brain_settings(unified_app_owners=str(owner_id))
    )

    await brain._deliver_unified(
        owner_id=owner_id,
        connector_account_id=channels["telegram"]["account_id"],
        recipient_id=channels["telegram"]["recipient_id"],
        provider="telegram",
        text_body="سؤال",
        idempotency_key="turn-note",
        turn_id=str(uuid.uuid4()),
    )
    await db_session.commit()

    row = (
        await db_session.execute(
            text(
                """
                SELECT delivery_note
                FROM kemet_app_messages
                WHERE owner_id = :owner_id
                """
            ),
            {"owner_id": owner_id},
        )
    ).mappings().first()

    assert row is not None
    note = row["delivery_note"]
    assert note["app"] == "approved"
    assert note["whatsapp"] == "window_closed"
    assert "مستني رسالة منك" in unified.delivery_line(note)
