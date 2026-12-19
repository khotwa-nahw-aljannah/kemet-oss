"""
Per-stage timing, before anything is tuned.

These hold two things: a stage that ran is recorded and the total is the sum
of the stages that exist, and the timing endpoint answers with a p50 and a
p95 for every stage. Neither existed before, which is why they fail on the
older build.
"""

from __future__ import annotations

import asyncio
import os
import uuid

from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app import timing
from app.db import get_session
from app.main import app as kemet_app


def _engine():
    return create_async_engine(
        os.environ["KEMET_TEST_DATABASE_URL"], poolclass=NullPool
    )


async def _seed_turn(factory):
    turn_id = uuid.uuid4()
    owner = uuid.uuid4()
    async with factory() as session:
        await session.execute(
            text("INSERT INTO kemet_users (id) VALUES (:o)"), {"o": owner}
        )
        await session.execute(
            text(
                """
                INSERT INTO kemet_turns (
                    id, owner_id, person_id, text, text_key,
                    first_provider, dedupe_bucket
                )
                VALUES (:t, :o, :o, 'q', 'q', 'whatsapp', now())
                """
            ),
            {"t": turn_id, "o": owner},
        )
        await session.commit()
    return turn_id


def test_a_stage_is_recorded_and_the_total_is_the_sum_of_what_ran():
    engine = _engine()
    factory = async_sessionmaker(engine, expire_on_commit=False)

    async def run():
        turn_id = await _seed_turn(factory)
        async with factory() as session:
            await timing.record(session, "search_ms", 12.5, turn_id=turn_id)
            await timing.record(session, "model_ms", 7.5, turn_id=turn_id)
            return (
                await session.execute(
                    text(
                        """
                        SELECT search_ms, model_ms, delivery_ms, total_ms
                        FROM kemet_turn_timings
                        WHERE turn_id = :t
                        """
                    ),
                    {"t": turn_id},
                )
            ).mappings().first()

    row = asyncio.run(run())
    asyncio.run(engine.dispose())

    assert row["search_ms"] == 12.5
    assert row["model_ms"] == 7.5
    # A stage that never ran stays empty rather than counting as a fast zero.
    assert row["delivery_ms"] is None
    assert row["total_ms"] == 20.0


def test_the_timing_endpoint_reports_every_stage():
    engine = _engine()
    factory = async_sessionmaker(engine, expire_on_commit=False)

    async def _test_session():
        async with factory() as session:
            yield session

    kemet_app.dependency_overrides[get_session] = _test_session
    try:
        # No context manager: entering it would run the app's lifespan, which
        # connects to the deployment DSN. The endpoint only needs the session.
        client = TestClient(kemet_app, raise_server_exceptions=False)
        response = client.get("/metrics/timing")
    finally:
        kemet_app.dependency_overrides.pop(get_session, None)

    assert response.status_code == 200, response.text[:300]
    body = response.json()
    for stage in ("queue", "db", "search", "model", "delivery"):
        assert stage in body["stages"], stage
        assert "p95_ms" in body["stages"][stage]
    assert "event_loop_lag_ms" in body

    asyncio.run(engine.dispose())


class _SlowClient:
    """A model that takes a measurable moment to answer."""

    def __init__(self, answer: str, seconds: float = 0.02):
        self.answer = answer
        self.seconds = seconds

    async def complete(self, messages):
        await asyncio.sleep(self.seconds)
        return self.answer


async def test_a_drafted_turn_records_every_stage_it_ran(
    db_session_factory, monkeypatch
):
    """A real turn fills queue, db, search and model, not just delivery."""
    from app.brain.drafting import BrainService
    from tests.test_unified_channels import brain_settings, seed_person

    owner = uuid.uuid4()
    async with db_session_factory() as session:
        channels = await seed_person(session, owner)

        class _Outcome:
            status = "ok"
            results: list = []
            cursor = None

        async def slow_search(*args, **kwargs):
            await asyncio.sleep(0.02)
            return _Outcome()

        # The search itself is scripted; how long it took is not.
        monkeypatch.setattr("app.web_search.search_outcome", slow_search)

        service = BrainService(
            session,
            settings=brain_settings(),
            client=_SlowClient("تمام يا أحمد، هجهزلك الجدول."),
        )

        # The request reaches us, then waits a measurable moment before the
        # turn exists, so the queue stage has something to report.
        timing.mark_arrival()
        await asyncio.sleep(0.03)

        result = await service.draft_for_inbound(
            account={
                "id": channels["telegram"]["account_id"],
                "owner_id": owner,
            },
            recipient_id=channels["telegram"]["recipient_id"],
            # سؤال محتاج بحث فعلًا: «جهزلي جدول مذاكرة» بقى مش محتاج بحث،
            # فالتيرن مابيسجّلش search_ms والاختبار بيفشل على سؤال مش بيبحث.
            # (١٩ ديسمبر ٢٠٢٦)
            inbound_text="من هو رئيس فرنسا دلوقتي؟",
            provider_message_id="tg:timing-1",
            provider="telegram",
        )
        assert result["status"] == "drafted", result

        row = (
            await session.execute(
                text(
                    """
                    SELECT m.queue_ms, m.db_ms, m.search_ms,
                           m.model_ms, m.delivery_ms, m.total_ms
                    FROM public.kemet_turns t
                    JOIN public.kemet_turn_timings m ON m.turn_id = t.id
                    WHERE t.owner_id = :owner
                    """
                ),
                {"owner": owner},
            )
        ).mappings().first()

    assert row is not None, "the turn was answered but nothing was timed"
    assert row["queue_ms"] >= 25
    assert row["db_ms"] > 0
    assert row["search_ms"] >= 15
    assert row["model_ms"] >= 15
    # Nothing has been delivered yet: the worker owns that stage.
    assert row["delivery_ms"] is None
    assert abs(
        row["total_ms"]
        - (row["queue_ms"] + row["db_ms"] + row["search_ms"] + row["model_ms"])
    ) < 0.01
