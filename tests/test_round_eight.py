"""Round eight.

Five findings, one test each: the pin has to travel in the image the tree
builds, a search that never ran must still tell the model it has no sources,
a turn the model left unanswered is finished rather than failed, WhatsApp
carries its wait in the body, and a parked row is counted, visible and
capped.
"""

from __future__ import annotations

import asyncio
import os
from types import SimpleNamespace

import httpx
import pytest
import pytest_asyncio
from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

import app.telegram_webhook as telegram_webhook
from app import web_search
from app.adapters.whatsapp import WhatsAppAPIError
from app.brain.drafting import BrainService
from app.brain.prompts import NO_REPLY_MARKER
from app.ops_api import delivery_counts

from tests.test_adapters import _whatsapp
from tests.test_brain_drafting import (
    ScriptedClient,
    account_for,
    brain_settings,
    identities,  # noqa: F401 - the fixture is re-exported for this module
)
from tests.test_integration_outbox_flow import (
    RateLimitedThenConfirmedAdapter,
    build_worker,
    create_approved_outbox,
    get_outbox_row,
    seed_connector,
)


@pytest_asyncio.fixture(loop_scope="function")
async def db_session(db_session_factory):
    async with db_session_factory() as session:
        yield session


# The sentences the reviewer produced: each asks whether something is
# available in Egypt, none carries a question mark or a question word.
AVAILABILITY_QUESTIONS = (
    "ينفع اشترك في شاهد من مصر",
    "الاشتراك في شاهد متاح في مصر",
    "عايز اشترك في نتفليكس بس مش عارف ينفع ولا لأ",
    "محتاج اعرف لو شاهد شغال في مصر",
    "is netflix available in egypt",
)

CLEAR_STATEMENTS = (
    "تمام",
    "شكرا",
    "ماشي",
    "صباح الخير",
    "ok",
    "أنا وصلت البيت دلوقتي",
    "",
)


def test_an_availability_question_is_a_question():
    for sentence in AVAILABILITY_QUESTIONS:
        assert web_search.looks_like_question(sentence), sentence


def test_a_clear_statement_still_skips_the_search():
    for sentence in CLEAR_STATEMENTS:
        assert not web_search.looks_like_question(sentence), sentence


async def test_a_skipped_search_still_tells_the_model_it_has_no_sources(
    db_session, identities, monkeypatch
):
    """No search means no sources, and the model has to be told that."""
    await seed_connector(db_session, identities)

    calls = []

    async def fake_search(query, **_kwargs):
        calls.append(query)
        return web_search.SearchOutcome("empty", [], providers=["stubbed"])

    monkeypatch.setattr(web_search, "search_outcome", fake_search)

    client = ScriptedClient("تمام يا أحمد.")
    service = BrainService(db_session, settings=brain_settings(), client=client)

    await service.draft_for_inbound(
        account=account_for(identities),
        recipient_id=identities["recipient_id"],
        inbound_text="أنا وصلت البيت دلوقتي",
        provider_message_id="wamid.EIGHT1",
    )

    assert calls == []
    sent = client.calls[0][-1].content
    assert "مفيش نتايج بحث" in sent


def test_a_marked_turn_is_skipped_and_the_retry_does_not_redraft(
    identities, monkeypatch
):
    """The model chose silence: that turn is finished, so the provider's
    retry is a duplicate and the model is not asked a second time."""
    from tests.test_telegram_webhook_claim import (
        CHAT,
        _account,
        _fake_request,
        _seed,
        _update,
    )

    engine = create_async_engine(
        os.environ["KEMET_TEST_DATABASE_URL"], poolclass=NullPool
    )
    factory = async_sessionmaker(engine, expire_on_commit=False)
    asyncio.run(_seed(factory, identities))
    account = asyncio.run(_account(factory))

    from app.brain import drafting as drafting_module

    real_service = drafting_module.BrainService
    clients = []

    def service_with_marker(session, settings=None, **kwargs):
        client = ScriptedClient(NO_REPLY_MARKER)
        clients.append(client)
        return real_service(
            session,
            settings=brain_settings(unified_channels=True),
            client=client,
        )

    monkeypatch.setattr(
        drafting_module, "BrainService", service_with_marker
    )

    request = _fake_request(factory)

    def _statement_update(update_id: int) -> dict:
        update = _update(update_id)
        update["message"]["text"] = "أنا خلصت المذاكرة النهاردة"
        return update

    first = asyncio.run(
        telegram_webhook.handle_telegram_message(
            request, account=account, update=_statement_update(900778)
        )
    )
    second = asyncio.run(
        telegram_webhook.handle_telegram_message(
            request, account=account, update=_statement_update(900778)
        )
    )

    assert first == "skipped"
    assert second == "duplicate"
    # One turn, one model call, and no draft for the retry to find.
    assert len(clients) == 1
    assert len(clients[0].calls) == 1

    async def _state():
        async with factory() as session:
            status = (
                await session.execute(
                    text(
                        "SELECT status FROM public.kemet_turns"
                        " ORDER BY created_at DESC LIMIT 1"
                    )
                )
            ).scalar()
            drafts = (
                await session.execute(
                    text(
                        "SELECT count(*) FROM public.kemet_connector_outbox"
                        " WHERE idempotency_key LIKE :k"
                    ),
                    {"k": f"%{CHAT}:900778"},
                )
            ).scalar_one()
        return status, drafts

    status, drafts = asyncio.run(_state())

    assert status == "skipped"
    assert drafts == 0

    asyncio.run(engine.dispose())


@pytest.mark.asyncio
async def test_whatsapp_reads_the_rate_limit_wait_from_the_error_body():
    """The wait can arrive in the body; the header is only the fallback."""

    def handler(request):
        return httpx.Response(
            429,
            json={
                "error": {
                    "message": "Too many messages",
                    "error_data": {"retry_after": 42},
                }
            },
        )

    async with httpx.AsyncClient(
        transport=httpx.MockTransport(handler)
    ) as client:
        with pytest.raises(WhatsAppAPIError) as error:
            await _whatsapp(client).send_text(
                recipient_id="15551234567",
                text="hi",
            )

    assert error.value.status_code == 429
    assert error.value.retry_after == 42.0


@pytest.mark.asyncio
async def test_whatsapp_falls_back_to_the_header_when_the_body_has_no_wait():
    def handler(request):
        return httpx.Response(
            429,
            json={"error": {"message": "rate limited"}},
            headers={"Retry-After": "7"},
        )

    async with httpx.AsyncClient(
        transport=httpx.MockTransport(handler)
    ) as client:
        with pytest.raises(WhatsAppAPIError) as error:
            await _whatsapp(client).send_text(
                recipient_id="15551234567",
                text="hi",
            )

    assert error.value.retry_after == 7.0


async def _park_one_row(db_session_factory, db_session, identities, monkeypatch):
    await seed_connector(db_session, identities)
    outbox_id = await create_approved_outbox(db_session, identities)

    adapter = RateLimitedThenConfirmedAdapter(retry_after=3600)
    worker = build_worker(db_session_factory, adapter)

    async def fake_sleep(seconds):
        return None

    monkeypatch.setattr("app.outbox_worker.asyncio.sleep", fake_sleep)

    assert await worker.run_once() is True
    return outbox_id


async def test_a_parked_row_writes_a_delivery_event(
    db_session_factory, db_session, identities, monkeypatch
):
    outbox_id = await _park_one_row(
        db_session_factory, db_session, identities, monkeypatch
    )

    async with db_session_factory() as session:
        row = await get_outbox_row(session, outbox_id)
        events = (
            await session.execute(
                text(
                    "SELECT event_type, event_payload"
                    " FROM kemet_delivery_events"
                    " WHERE outbox_id = :o ORDER BY created_at"
                ),
                {"o": outbox_id},
            )
        ).mappings().all()

    deferred = [e for e in events if e["event_type"] == "deferred"]

    assert row["status"] == "queued"
    assert row["defer_count"] == 1
    assert len(deferred) == 1
    assert float(deferred[0]["event_payload"]["retry_after"]) == 3600.0


async def test_a_row_parked_past_the_cap_is_failed(
    db_session_factory, db_session, identities, monkeypatch
):
    """A sustained 429 must surface, not park one message for ever."""
    from app.outbox_worker import MAX_DEFERRALS

    await seed_connector(db_session, identities)
    outbox_id = await create_approved_outbox(db_session, identities)
    await db_session.execute(
        text(
            "UPDATE kemet_connector_outbox SET defer_count = :n WHERE id = :o"
        ),
        {"n": MAX_DEFERRALS, "o": outbox_id},
    )
    await db_session.commit()

    adapter = RateLimitedThenConfirmedAdapter(retry_after=3600)
    worker = build_worker(db_session_factory, adapter)

    async def fake_sleep(seconds):
        return None

    monkeypatch.setattr("app.outbox_worker.asyncio.sleep", fake_sleep)

    assert await worker.run_once() is True

    async with db_session_factory() as session:
        row = await get_outbox_row(session, outbox_id)
        failed = (
            await session.execute(
                text(
                    "SELECT count(*) FROM kemet_delivery_events"
                    " WHERE outbox_id = :o AND event_type = 'failed'"
                ),
                {"o": outbox_id},
            )
        ).scalar_one()

    assert row["status"] == "failed"
    assert row["last_delivery_error_code"] == "DeferralCap"
    assert failed == 1


async def test_the_counter_shows_parked_rows(
    db_session_factory, db_session, identities, monkeypatch
):
    await _park_one_row(
        db_session_factory, db_session, identities, monkeypatch
    )

    async with db_session_factory() as session:
        counts = await delivery_counts(
            session=session,
            user=SimpleNamespace(id=identities["owner_id"]),
        )

    assert counts["parked"]["now"] >= 1
    assert counts["parked"]["worst_deferrals"] >= 1
    assert counts["windows"]["last_day"]["deferred"] >= 1
