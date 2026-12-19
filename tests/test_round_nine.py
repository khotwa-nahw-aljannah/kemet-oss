"""Round nine.

Two corrections from the round-eight verdict. The deferral cap now fires on
the parking its constant names rather than one past it, and the dead skip
branch that sat behind the fallback reply is gone.
"""

from __future__ import annotations

from pathlib import Path

import pytest_asyncio
from sqlalchemy import text

from app.adapters.errors import ProviderError
from app.outbox_worker import MAX_DEFERRALS

from tests.test_brain_drafting import identities  # noqa: F401 - fixture re-exported
from tests.test_integration_outbox_flow import (
    FakeAdapter,
    build_worker,
    create_approved_outbox,
    get_outbox_row,
    seed_connector,
)


class AlwaysRateLimitedAdapter(FakeAdapter):
    """The provider asks for a wait on every attempt."""

    def __init__(self, retry_after=3600.0):
        super().__init__(result="confirmed")
        self.retry_after = retry_after

    async def send_text(self, *, recipient_id, text):
        raise ProviderError(
            "rate limited",
            status_code=429,
            retryable=True,
            retry_after=self.retry_after,
        )


@pytest_asyncio.fixture(loop_scope="function")
async def db_session(db_session_factory):
    async with db_session_factory() as session:
        yield session


async def _ready_to_claim(db_session, outbox_id):
    """Clear the wait a parking left behind, so the next pass claims it."""
    await db_session.execute(
        text(
            "UPDATE kemet_connector_outbox"
            " SET next_attempt_at = now() - interval '1 second'"
            " WHERE id = :o"
        ),
        {"o": outbox_id},
    )
    await db_session.commit()


async def _row(db_session_factory, outbox_id):
    async with db_session_factory() as session:
        return await get_outbox_row(session, outbox_id)


async def test_a_row_parked_exactly_max_times_still_sends(
    db_session_factory, db_session, identities, monkeypatch
):
    """The number in the code is the number of parkings the row receives."""
    await seed_connector(db_session, identities)
    outbox_id = await create_approved_outbox(db_session, identities)

    async def fake_sleep(seconds):
        return None

    monkeypatch.setattr("app.outbox_worker.asyncio.sleep", fake_sleep)

    worker = build_worker(db_session_factory, AlwaysRateLimitedAdapter())
    for parking in range(1, MAX_DEFERRALS + 1):
        await _ready_to_claim(db_session, outbox_id)
        assert await worker.run_once() is True
        row = await _row(db_session_factory, outbox_id)
        assert row["defer_count"] == parking
        assert row["status"] == "queued"
        assert row["delivery_outcome"] == "pending"

    # Every parking is used and the row is still alive: the cap did not
    # quietly spend a parking it never gave the row.
    await _ready_to_claim(db_session, outbox_id)
    confirming = build_worker(
        db_session_factory, FakeAdapter(result="confirmed")
    )
    assert await confirming.run_once() is True

    row = await _row(db_session_factory, outbox_id)
    assert row["status"] == "sent"
    assert row["defer_count"] == MAX_DEFERRALS


async def test_the_parking_after_the_cap_fails_the_row_without_counting(
    db_session_factory, db_session, identities, monkeypatch
):
    """Past the cap the row fails, and the refused parking does not count."""
    await seed_connector(db_session, identities)
    outbox_id = await create_approved_outbox(db_session, identities)
    await db_session.execute(
        text("UPDATE kemet_connector_outbox SET defer_count = :n WHERE id = :o"),
        {"n": MAX_DEFERRALS, "o": outbox_id},
    )
    await db_session.commit()

    async def fake_sleep(seconds):
        return None

    monkeypatch.setattr("app.outbox_worker.asyncio.sleep", fake_sleep)

    worker = build_worker(db_session_factory, AlwaysRateLimitedAdapter())
    assert await worker.run_once() is True

    row = await _row(db_session_factory, outbox_id)
    assert row["status"] == "failed"
    assert row["last_delivery_error_code"] == "DeferralCap"
    assert row["defer_count"] == MAX_DEFERRALS

    async with db_session_factory() as session:
        deferred = (
            await session.execute(
                text(
                    "SELECT count(*) FROM kemet_delivery_events"
                    " WHERE outbox_id = :o AND event_type = 'deferred'"
                ),
                {"o": outbox_id},
            )
        ).scalar_one()
        failed = (
            await session.execute(
                text(
                    "SELECT count(*) FROM kemet_delivery_events"
                    " WHERE outbox_id = :o AND event_type = 'failed'"
                ),
                {"o": outbox_id},
            )
        ).scalar_one()

    assert deferred == 0
    assert failed == 1


def test_the_fallback_is_the_only_reply_path_past_the_model():
    """The fallback always returns words, so a skip after it cannot run."""
    drafting = Path(__file__).resolve().parents[1] / "app" / "brain" / "drafting.py"
    source = drafting.read_text(encoding="utf-8")
    assert source.count('status="skipped"') == 1, (
        "the model's no-reply marker is the only way a turn finishes without"
        " words; _fallback_reply always returns text, so any second skip"
        " branch after it is unreachable code"
    )
