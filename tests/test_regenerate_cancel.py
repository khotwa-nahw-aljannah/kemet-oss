"""A regenerated preview cancels the old one instead of deleting it."""

from __future__ import annotations

from uuid import uuid4

from sqlalchemy import text

from app.outbox_repository import OutboxRepository


async def _seed(session):
    """An owner, a connector account and a trusted recipient, ready for drafts."""
    owner_id = uuid4()
    connector_id = uuid4()
    recipient_id = uuid4()
    await session.execute(
        text("INSERT INTO kemet_users (id) VALUES (:id)"), {"id": owner_id}
    )
    await session.execute(
        text(
            "INSERT INTO kemet_connector_accounts "
            "(id, owner_id, provider, external_account_id, credential_ref) "
            "VALUES (:c, :o, 'telegram', :ext, 'secret://telegram')"
        ),
        {"c": connector_id, "o": owner_id, "ext": f"bot-{connector_id}"},
    )
    await session.execute(
        text(
            "INSERT INTO kemet_trusted_recipients "
            "(id, owner_id, connector_account_id, provider, provider_recipient_id) "
            "VALUES (:r, :o, :c, 'telegram', :handle)"
        ),
        {"r": recipient_id, "o": owner_id, "c": connector_id, "handle": f"user-{recipient_id}"},
    )
    await session.commit()
    return owner_id, connector_id, recipient_id


async def _draft(session, owner_id, connector_id, recipient_id, text_value: str):
    draft = await OutboxRepository(session).create_draft(
        owner_id=owner_id,
        connector_account_id=connector_id,
        recipient_id=recipient_id,
        provider="telegram",
        message_kind="text",
        payload={"text": text_value},
        idempotency_key=f"regenerate-test:{text_value}",
    )
    await session.commit()
    return draft


async def _status(session, outbox_id):
    row = await session.execute(
        text("SELECT status FROM kemet_connector_outbox WHERE id = :id"),
        {"id": outbox_id},
    )
    return row.scalar_one()


async def test_a_pending_preview_is_cancelled_not_deleted(db_session):
    owner_id, connector_id, recipient_id = await _seed(db_session)
    old = await _draft(db_session, owner_id, connector_id, recipient_id, "القديم")

    cancelled = await OutboxRepository(db_session).cancel_pending_for_recipient(
        owner_id=owner_id, recipient_id=recipient_id
    )
    await db_session.commit()

    assert cancelled == 1
    assert await _status(db_session, old["id"]) == "cancelled"
    # The row is still there with its text: nothing was deleted.
    payload = await db_session.execute(
        text("SELECT payload->>'text' FROM kemet_connector_outbox WHERE id = :id"),
        {"id": old["id"]},
    )
    assert payload.scalar_one() == "القديم"


async def test_the_new_preview_stays_a_draft_waiting_for_approval(db_session):
    owner_id, connector_id, recipient_id = await _seed(db_session)
    await _draft(db_session, owner_id, connector_id, recipient_id, "القديم")
    await OutboxRepository(db_session).cancel_pending_for_recipient(
        owner_id=owner_id, recipient_id=recipient_id
    )
    fresh = await _draft(db_session, owner_id, connector_id, recipient_id, "الجديد")
    await db_session.commit()

    assert await _status(db_session, fresh["id"]) == "draft"


async def test_another_persons_preview_is_not_cancelled(db_session):
    await _seed(db_session)
    other_owner, other_connector, recipient_id = await _seed(db_session)
    old = await _draft(db_session, other_owner, other_connector, recipient_id, "مش بتاعي")

    cancelled = await OutboxRepository(db_session).cancel_pending_for_recipient(
        owner_id=uuid4(), recipient_id=recipient_id
    )
    await db_session.commit()

    assert cancelled == 0
    assert await _status(db_session, old["id"]) == "draft"
