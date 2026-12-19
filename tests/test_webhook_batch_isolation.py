"""One unreadable change in a Meta batch must not discard its siblings.

Meta puts several entries and changes in one POST. A change whose shape the app
cannot read used to raise inside the single transaction that handles the whole
batch, so every sibling message in the same request was rolled back and lost,
and Meta got an error for a batch it had delivered correctly. Each change is
handled on its own now.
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


def _batch_with_a_broken_sibling(message_id: str) -> dict:
    payload = inbound_payload(message_id=message_id)
    good = payload["entry"][0]
    broken = {
        "id": "waba-broken",
        "changes": [
            # A shape the app cannot read: value has to be an object.
            {"field": "messages", "value": "not-an-object"},
        ],
    }
    payload["entry"] = [broken, good]
    return payload


@pytest.mark.asyncio
async def test_a_broken_change_does_not_lose_the_rest_of_the_batch(
    db_session, db_session_factory
):
    ids = make_identities()
    await seed_connector(db_session, ids, set_consent=False)

    body = json.dumps(
        _batch_with_a_broken_sibling("wamid.SURVIVOR"), separators=(",", ":")
    ).encode("utf-8")
    client = webhook_client(db_session_factory)

    response = client.post(
        "/webhooks/whatsapp",
        content=body,
        headers={
            "X-Hub-Signature-256": meta_signature(body),
            "Content-Type": "application/json",
        },
    )

    assert response.status_code == 200, response.text

    async with db_session_factory() as fresh:
        kept = await fresh.scalar(
            text(
                "SELECT count(*) FROM public.kemet_inbound_messages"
                " WHERE provider_message_id = :message_id"
            ),
            {"message_id": "wamid.SURVIVOR"},
        )

    assert kept == 1, (
        "the valid message in the batch was lost because a sibling change "
        "could not be read"
    )


def _batch_with_a_status_and_a_failing_inbound() -> dict:
    payload = inbound_payload(message_id="wamid.FAILED")
    value = payload["entry"][0]["changes"][0]["value"]
    value["statuses"] = [
        {
            "id": "wamid.STATUS1",
            "status": "delivered",
            "timestamp": "1700000000",
            "recipient_id": "15551234567",
        }
    ]
    return payload


@pytest.mark.asyncio
async def test_counts_report_only_what_committed(
    db_session, db_session_factory, monkeypatch
):
    """A change that fails must not leave its counts in the response.

    The status is counted before the inbound half of the same change raises,
    and the savepoint rolls both halves back. The counts travel with the rows:
    reporting a status that was rolled back would tell Meta a batch landed when
    it did not.
    """
    ids = make_identities()
    await seed_connector(db_session, ids, set_consent=False)

    async def _boom(*args, **kwargs):
        raise RuntimeError("inbound half failed after the status was counted")

    monkeypatch.setattr("app.whatsapp_webhook.process_whatsapp_inbound", _boom)

    body = json.dumps(
        _batch_with_a_status_and_a_failing_inbound(), separators=(",", ":")
    ).encode("utf-8")
    client = webhook_client(db_session_factory)

    response = client.post(
        "/webhooks/whatsapp",
        content=body,
        headers={
            "X-Hub-Signature-256": meta_signature(body),
            "Content-Type": "application/json",
        },
    )

    assert response.status_code == 200, response.text
    counts = response.json()["counts"]
    assert counts["recorded"] == 0, counts
    assert counts["unmatched"] == 0, counts
    assert counts["ignored"] == 1, counts
