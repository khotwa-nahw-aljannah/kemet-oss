"""Meta can deliver the same event twice, hours apart.

The retry after a slow or failed acknowledgement is not back-to-back with the
first delivery: Meta waits and sends it again. Deduplication that only holds
inside one request, or inside a short window, would record the message twice
and answer it twice.
"""

import json

import pytest
from sqlalchemy import text

from tests.test_integration_outbox_flow import seed_connector
from tests.test_whatsapp_webhook_flow import (
    inbound_payload,
    make_identities,
    meta_signature,
    webhook_client,
)


def _post(client, payload: dict):
    body = json.dumps(payload, separators=(",", ":")).encode("utf-8")
    return client.post(
        "/webhooks/whatsapp",
        content=body,
        headers={
            "X-Hub-Signature-256": meta_signature(body),
            "Content-Type": "application/json",
        },
    )


@pytest.mark.asyncio
async def test_the_same_inbound_message_delivered_again_is_not_recorded_twice(
    db_session, db_session_factory
):
    ids = make_identities()
    await seed_connector(db_session, ids, set_consent=False)

    payload = inbound_payload(message_id="wamid.REPEAT1")
    client = webhook_client(db_session_factory)

    first = _post(client, payload)
    assert first.status_code == 200, first.text
    assert first.json()["counts"]["recorded"] == 1, first.text

    # The provider's retry arrives later, as its own request with its own
    # signature: nothing about it says it is a repeat.
    second = _post(client, payload)
    assert second.status_code == 200, second.text
    assert second.json()["counts"]["recorded"] == 0, second.text
    assert second.json()["counts"]["duplicates"] == 1, second.text

    async with db_session_factory() as fresh:
        kept = await fresh.scalar(
            text(
                "SELECT count(*) FROM public.kemet_inbound_messages"
                " WHERE provider_message_id = :message_id"
            ),
            {"message_id": "wamid.REPEAT1"},
        )

    assert kept == 1, "the same message was stored twice"


@pytest.mark.asyncio
async def test_the_same_status_delivered_again_is_not_recorded_twice(
    db_session, db_session_factory
):
    ids = make_identities()
    await seed_connector(db_session, ids, set_consent=False)

    payload = inbound_payload(message_id="wamid.STATUSREPEAT")
    value = payload["entry"][0]["changes"][0]["value"]
    value.pop("messages", None)
    value["statuses"] = [
        {
            "id": "wamid.STATUS9",
            "status": "delivered",
            "timestamp": "1700000500",
            "recipient_id": "15551234567",
        }
    ]

    client = webhook_client(db_session_factory)
    first = _post(client, payload)
    assert first.status_code == 200, first.text

    second = _post(client, payload)
    assert second.status_code == 200, second.text
    counts = second.json()["counts"]
    assert counts["duplicates"] >= 1, counts
    assert counts["recorded"] == 0, counts
