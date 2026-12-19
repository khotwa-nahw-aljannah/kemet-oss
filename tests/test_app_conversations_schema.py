"""App conversations are additive: new tables, and the channel tables untouched."""

from __future__ import annotations

from uuid import uuid4

from sqlalchemy import text


async def test_a_conversation_and_its_messages_round_trip(db_session):
    owner_id = uuid4()
    await db_session.execute(text("INSERT INTO kemet_users (id) VALUES (:id)"), {"id": owner_id})
    conversation = await db_session.execute(
        text(
            "INSERT INTO kemet_app_conversations (owner_id, title) "
            "VALUES (:o, 'مراجعة النحو') RETURNING id"
        ),
        {"o": owner_id},
    )
    conversation_id = conversation.scalar_one()
    await db_session.execute(
        text(
            "INSERT INTO kemet_app_messages (conversation_id, owner_id, direction, body) "
            "VALUES (:c, :o, 'inbound', 'اشرحلي المبتدأ')"
        ),
        {"c": conversation_id, "o": owner_id},
    )
    await db_session.commit()

    body = await db_session.execute(
        text("SELECT body FROM kemet_app_messages WHERE conversation_id = :c"),
        {"c": conversation_id},
    )
    assert body.scalar_one() == "اشرحلي المبتدأ"


async def test_only_two_directions_are_accepted(db_session):
    owner_id = uuid4()
    await db_session.execute(text("INSERT INTO kemet_users (id) VALUES (:id)"), {"id": owner_id})
    conversation = await db_session.execute(
        text("INSERT INTO kemet_app_conversations (owner_id) VALUES (:o) RETURNING id"),
        {"o": owner_id},
    )
    conversation_id = conversation.scalar_one()
    try:
        await db_session.execute(
            text(
                "INSERT INTO kemet_app_messages (conversation_id, owner_id, direction, body) "
                "VALUES (:c, :o, 'sideways', 'نص')"
            ),
            {"c": conversation_id, "o": owner_id},
        )
        await db_session.commit()
    except Exception:
        await db_session.rollback()
        return
    raise AssertionError("an unknown direction was accepted")


async def test_deleting_a_conversation_takes_its_messages(db_session):
    owner_id = uuid4()
    await db_session.execute(text("INSERT INTO kemet_users (id) VALUES (:id)"), {"id": owner_id})
    conversation = await db_session.execute(
        text("INSERT INTO kemet_app_conversations (owner_id) VALUES (:o) RETURNING id"),
        {"o": owner_id},
    )
    conversation_id = conversation.scalar_one()
    await db_session.execute(
        text(
            "INSERT INTO kemet_app_messages (conversation_id, owner_id, direction, body) "
            "VALUES (:c, :o, 'outbound', 'رد')"
        ),
        {"c": conversation_id, "o": owner_id},
    )
    await db_session.execute(
        text("DELETE FROM kemet_app_conversations WHERE id = :c"), {"c": conversation_id}
    )
    await db_session.commit()
    left = await db_session.execute(
        text("SELECT count(*) FROM kemet_app_messages WHERE conversation_id = :c"),
        {"c": conversation_id},
    )
    assert left.scalar_one() == 0
