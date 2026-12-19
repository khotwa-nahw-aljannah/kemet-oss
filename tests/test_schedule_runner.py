import asyncio
import os
from datetime import datetime, timezone

from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app import schedule_runner
from app.brain import scheduler


def _run(coro):
    return asyncio.run(coro)


async def _with_session(callback):
    engine = create_async_engine(os.environ["KEMET_TEST_DATABASE_URL"])
    factory = async_sessionmaker(engine, expire_on_commit=False)
    async with factory() as session:
        await scheduler.ensure_tables(session)
        await session.execute(text("DELETE FROM public.kemet_schedules WHERE user_id LIKE 'run-%'"))
        await session.commit()
        try:
            return await callback(session)
        finally:
            await session.execute(text("DELETE FROM public.kemet_schedules WHERE user_id LIKE 'run-%'"))
            await session.commit()
            await engine.dispose()


async def _make_due(session, user_id="run-1", action="اشرب مياه", channel="telegram",
                    chat_id="555"):
    added = await scheduler.add(session, user_id=user_id, action=action,
                                kind="every_seconds", expression="3600",
                                channel=channel, chat_id=chat_id)
    await session.execute(
        text("UPDATE public.kemet_schedules SET next_run_at = now() - interval '1 minute' "
             "WHERE id = :id"), {"id": added["id"]})
    await session.commit()
    return added


def test_due_item_is_sent_and_marked():
    async def check(session):
        added = await _make_due(session)
        sent = []

        async def fake_send(item, body):
            sent.append((item["id"], body))

        summary = await schedule_runner.run_once(session, send=fake_send)
        rows = await scheduler.listing(session, "run-1")
        history = await scheduler.history(session, "run-1", added["id"])
        return summary, sent, rows, history

    summary, sent, rows, history = _run(_with_session(check))
    assert summary["sent"] == 1 and summary["failed"] == 0
    assert sent[0][1] == "اشرب مياه"
    assert rows[0]["run_count"] == 1
    assert history[0]["status"] == "ok"


def test_failed_send_is_recorded_not_swallowed():
    async def check(session):
        added = await _make_due(session, user_id="run-2")

        async def broken_send(item, body):
            raise schedule_runner.DeliveryUnavailable("مفيش قناة")

        summary = await schedule_runner.run_once(session, send=broken_send)
        history = await scheduler.history(session, "run-2", added["id"])
        return summary, history

    summary, history = _run(_with_session(check))
    assert summary["failed"] == 1
    assert history[0]["status"] == "failed"
    assert "DeliveryUnavailable" in history[0]["note"]


def test_nothing_due_means_no_sends():
    async def check(session):
        await scheduler.add(session, user_id="run-3", action="بعدين",
                            kind="every_seconds", expression="3600",
                            channel="telegram", chat_id="1")
        calls = []

        async def fake_send(item, body):
            calls.append(item)

        return await schedule_runner.run_once(session, send=fake_send), calls

    summary, calls = _run(_with_session(check))
    assert summary["due"] == 0 and summary["sent"] == 0 and summary["failed"] == 0
    assert calls == []


def test_compose_keeps_action_and_payload():
    assert schedule_runner.compose({"action": "تنبيه", "payload": "قبل الامتحان"}) == "تنبيه\nقبل الامتحان"
    assert schedule_runner.compose({"action": "تنبيه"}) == "تنبيه"


def test_runner_can_be_disabled_by_env(monkeypatch):
    monkeypatch.setenv("KEMET_SCHEDULE_RUNNER", "0")
    assert schedule_runner.enabled() is False
    assert schedule_runner.start() is None


def test_default_send_refuses_without_channel_or_handle():
    import pytest

    async def check():
        with pytest.raises(schedule_runner.DeliveryUnavailable):
            await schedule_runner._default_send({"user_id": "u", "channel": "", "chat_id": ""}, "نص")
        with pytest.raises(schedule_runner.DeliveryUnavailable):
            await schedule_runner._default_send(
                {"user_id": "not-a-uuid", "channel": "telegram", "chat_id": "1"}, "نص")

    asyncio.run(check())


def test_default_send_uses_trusted_recipient_and_outbox(monkeypatch):
    calls = {}

    class FakeResult:
        def mappings(self):
            class M:
                def first(self):
                    return {"id": "recipient-1", "owner_id": "owner-1",
                            "connector_account_id": "acct-1", "provider": "telegram"}
            return M()

    class FakeSession:
        async def execute(self, statement, params):
            calls["lookup"] = params
            return FakeResult()

        async def commit(self):
            calls["commit"] = True

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return False

    class FakeRepository:
        def __init__(self, session):
            pass

        async def create_draft(self, **kwargs):
            calls["draft"] = kwargs
            return {"id": "out-1", "payload_digest": "digest"}

        async def approve(self, **kwargs):
            calls["approve"] = kwargs

    import uuid

    import app.db as database
    import app.outbox_repository as repository_module

    monkeypatch.setattr(database, "SessionFactory", lambda: FakeSession())
    monkeypatch.setattr(repository_module, "OutboxRepository", FakeRepository)

    asyncio.run(schedule_runner._default_send(
        {"id": 7, "user_id": str(uuid.uuid4()), "channel": "telegram", "chat_id": "555"},
        "تنبيه"))
    assert calls["lookup"]["provider"] == "telegram"
    assert calls["draft"]["payload"] == {"text": "تنبيه"}
    assert calls["draft"]["idempotency_key"].startswith("schedule:7:")
    assert calls["approve"]["outbox_id"] == "out-1"


def test_single_trusted_recipient_is_used_when_channel_missing(monkeypatch):
    import uuid

    import pytest

    import app.db as db_module

    class FakeResult:
        def __init__(self, rows):
            self._rows = rows

        def fetchall(self):
            return self._rows

    class FakeSession:
        def __init__(self, rows):
            self._rows = rows

        async def execute(self, statement, params):
            return FakeResult(self._rows)

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return False

    monkeypatch.setattr(db_module, "SessionFactory", lambda: FakeSession([("telegram", "555")]))
    assert asyncio.run(schedule_runner._single_trusted_target(str(uuid.uuid4()))) == ("telegram", "555")

    monkeypatch.setattr(db_module, "SessionFactory",
                        lambda: FakeSession([("telegram", "555"), ("whatsapp", "666")]))
    with pytest.raises(schedule_runner.DeliveryUnavailable):
        asyncio.run(schedule_runner._single_trusted_target(str(uuid.uuid4())))

    monkeypatch.setattr(db_module, "SessionFactory", lambda: FakeSession([]))
    with pytest.raises(schedule_runner.DeliveryUnavailable):
        asyncio.run(schedule_runner._single_trusted_target(str(uuid.uuid4())))


def test_default_send_commits_the_outbox_row(monkeypatch):
    """المستودع بيشتغل على معاملة المتصل — من غير commit الرسالة بتتمسح.

    اتأكدت لايف قبل الإصلاح: الجدولة قالت «اتبعتت» وoutbox فضل 0→0.
    """
    import uuid

    import app.db as database
    import app.outbox_repository as repository_module

    seen = {"committed": False}

    class FakeResult:
        def mappings(self):
            class M:
                def first(self):
                    return {"id": "r-1", "owner_id": "o-1",
                            "connector_account_id": "a-1", "provider": "telegram"}
            return M()

    class FakeSession:
        async def execute(self, statement, params):
            return FakeResult()

        async def commit(self):
            seen["committed"] = True

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return False

    class FakeRepository:
        def __init__(self, session):
            pass

        async def create_draft(self, **kwargs):
            return {"id": "out-1", "payload_digest": "digest"}

        async def approve(self, **kwargs):
            return None

    monkeypatch.setattr(database, "SessionFactory", lambda: FakeSession())
    monkeypatch.setattr(repository_module, "OutboxRepository", FakeRepository)

    asyncio.run(schedule_runner._default_send(
        {"id": 9, "user_id": str(uuid.uuid4()), "channel": "telegram", "chat_id": "555"},
        "تنبيه"))
    assert seen["committed"] is True
