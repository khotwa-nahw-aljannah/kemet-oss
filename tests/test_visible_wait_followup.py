"""
The wait that actually happens: a search that outlives the reply.

The holding line goes out inside the turn, the search finishes in the
background, and the answer is a separate draft with no turn id. Without a
rule for that case the answer arrives as a second message and the holding
line stands there wrong. These tests hold the rule: the followup answer
replaces the standing holding line on Telegram.
"""

from __future__ import annotations

import uuid

import pytest
from sqlalchemy import text

from app.outbox_repository import OutboxRepository
from app.outbox_worker import HOLDING_LINE_PREFIX
from app.web_search import STILL_SEARCHING
from tests.test_integration_outbox_flow import (
    build_worker,
    identities,  # noqa: F401 - the fixture lives in that module
    seed_connector,
)


class RecordingAdapter:
    def __init__(self, provider_message_id="tg-1"):
        self.provider_message_id = provider_message_id
        self.sent = []
        self.edited = []

    async def send_text(self, *, recipient_id, text):
        self.sent.append(text)
        return {"accepted": True, "provider_message_id": self.provider_message_id}

    async def edit_text(self, *, recipient_id, message_id, text):
        self.edited.append((message_id, text))
        return {"accepted": True, "provider_message_id": message_id}


async def _queue(session, identities, *, text_body, idempotency_key):
    repository = OutboxRepository(session)
    record = await repository.create_draft(
        owner_id=identities["owner_id"],
        connector_account_id=identities["account_id"],
        recipient_id=identities["recipient_id"],
        provider="telegram",
        message_kind="text",
        payload={"text": text_body},
        idempotency_key=idempotency_key,
    )
    outbox_id = record["id"] if isinstance(record, dict) else record.id
    digest = (
        record["payload_digest"]
        if isinstance(record, dict)
        else record.payload_digest
    )
    await repository.approve(
        owner_id=identities["owner_id"],
        outbox_id=outbox_id,
        expected_payload_digest=digest,
    )
    await session.execute(
        text(
            """
            UPDATE kemet_connector_outbox
            SET status = 'queued', queued_at = now()
            WHERE id = :outbox_id
            """
        ),
        {"outbox_id": outbox_id},
    )
    await session.commit()
    return outbox_id


def test_the_prefix_is_the_line_that_actually_goes_out():
    # The worker matches the holding line by its opening, so the two cannot
    # drift apart without this failing.
    assert STILL_SEARCHING.startswith(HOLDING_LINE_PREFIX)


@pytest.mark.asyncio
async def test_the_followup_answer_replaces_the_holding_line(
    db_session_factory, db_session, identities
):
    await seed_connector(
        db_session,
        identities,
        provider="telegram",
        provider_recipient_id="1553990478",
    )

    await _queue(
        db_session,
        identities,
        text_body=STILL_SEARCHING,
        idempotency_key=f"turn-{uuid.uuid4()}",
    )
    adapter = RecordingAdapter("tg-1")
    worker = build_worker(db_session_factory, adapter)
    assert await worker.run_once() is True
    assert adapter.sent == [STILL_SEARCHING]

    await _queue(
        db_session,
        identities,
        text_body="الجواب",
        idempotency_key=(
            f"search-followup:telegram:{identities['recipient_id']}:123:1"
        ),
    )
    assert await worker.run_once() is True

    # The answer edits the line that is on screen instead of adding a second
    # message under it.
    assert adapter.sent == [STILL_SEARCHING]
    assert adapter.edited == [("tg-1", "الجواب")]
