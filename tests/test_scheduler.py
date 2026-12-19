import asyncio
import os
from datetime import datetime, timedelta, timezone

from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.brain import scheduler


def _run(coro):
    return asyncio.run(coro)


async def _with_session(callback):
    engine = create_async_engine(os.environ["KEMET_TEST_DATABASE_URL"])
    factory = async_sessionmaker(engine, expire_on_commit=False)
    async with factory() as session:
        await scheduler.ensure_tables(session)
        await session.execute(text("DELETE FROM public.kemet_schedules WHERE user_id LIKE 'sched-%'"))
        await session.commit()
        try:
            return await callback(session)
        finally:
            await session.execute(text("DELETE FROM public.kemet_schedules WHERE user_id LIKE 'sched-%'"))
            await session.commit()
            await engine.dispose()


def test_every_seconds_next_run_is_in_the_future():
    now = datetime(2026, 12, 15, 12, 0, tzinfo=timezone.utc)
    nxt = scheduler.next_run("every_seconds", "3600", "Africa/Cairo", after=now)
    assert nxt == now + timedelta(seconds=3600)


def test_every_seconds_bounds_are_enforced():
    import pytest

    with pytest.raises(ValueError):
        scheduler.next_run("every_seconds", "5", "Africa/Cairo")
    with pytest.raises(ValueError):
        scheduler.next_run("every_seconds", "9999999", "Africa/Cairo")


def test_at_uses_the_given_timezone():
    nxt = scheduler.next_run("at", "2026-12-20T09:30:00", "Africa/Cairo")
    assert nxt.astimezone(timezone.utc).hour == 7   # القاهرة = UTC+2


def test_cron_matches_daily_nine():
    moment = datetime(2026, 12, 15, 9, 0)
    assert scheduler.cron_matches("0 9 * * *", moment) is True
    assert scheduler.cron_matches("0 9 * * *", moment.replace(hour=10)) is False


def test_cron_supports_lists_ranges_and_steps():
    assert scheduler.cron_matches("0 9,21 * * *", datetime(2026, 12, 15, 21, 0))
    assert scheduler.cron_matches("*/15 * * * *", datetime(2026, 12, 15, 9, 45))
    assert scheduler.cron_matches("0 9 * * 0-3", datetime(2026, 12, 15, 9, 0))  # الثلاثاء = 2
    assert not scheduler.cron_matches("0 9 * * 5", datetime(2026, 12, 15, 9, 0))


def test_add_list_enable_disable_remove():
    async def check(session):
        added = await scheduler.add(session, user_id="sched-1", action="ذكّرني أشرب مياه",
                                    kind="every_seconds", expression="3600")
        rows = await scheduler.listing(session, "sched-1")
        disabled = await scheduler.set_enabled(session, "sched-1", added["id"], False)
        after_disable = await scheduler.listing(session, "sched-1")
        removed = await scheduler.remove(session, "sched-1", added["id"])
        final = await scheduler.listing(session, "sched-1")
        return added, rows, disabled, after_disable, removed, final

    added, rows, disabled, after_disable, removed, final = _run(_with_session(check))
    assert added["id"] > 0 and added["next_run_at"]
    assert len(rows) == 1 and rows[0]["enabled"] is True
    assert disabled is True and after_disable[0]["enabled"] is False
    assert removed is True and final == []


def test_due_picks_only_what_is_time_and_mark_ran_advances():
    async def check(session):
        added = await scheduler.add(session, user_id="sched-2", action="تنبيه",
                                    kind="every_seconds", expression="3600")
        before = await scheduler.due(session)
        await session.execute(text("UPDATE public.kemet_schedules SET next_run_at = now() - interval '1 minute' WHERE id = :id"), {"id": added["id"]})
        await session.commit()
        after = await scheduler.due(session)
        await scheduler.mark_ran(session, added["id"], "ok", "اتنفذت")
        rows = await scheduler.listing(session, "sched-2")
        hist = await scheduler.history(session, "sched-2", added["id"])
        return before, after, rows, hist

    before, after, rows, hist = _run(_with_session(check))
    assert all(item["id"] != after[0]["id"] for item in before) if before else True
    assert any(item["id"] for item in after)
    assert rows[0]["run_count"] == 1
    assert hist and hist[0]["status"] == "ok"


def test_update_changes_expression_and_recomputes():
    async def check(session):
        added = await scheduler.add(session, user_id="sched-3", action="تنبيه",
                                    kind="every_seconds", expression="3600")
        ok = await scheduler.update(session, "sched-3", added["id"], expression="7200")
        rows = await scheduler.listing(session, "sched-3")
        return ok, rows

    ok, rows = _run(_with_session(check))
    assert ok is True and rows[0]["expression"] == "7200"


def test_one_shot_disables_itself_after_running():
    async def check(session):
        added = await scheduler.add(session, user_id="sched-4", action="مرة واحدة",
                                    kind="at", expression="2026-12-15T23:00:00")
        await scheduler.mark_ran(session, added["id"])
        return await scheduler.listing(session, "sched-4")

    rows = _run(_with_session(check))
    assert rows[0]["enabled"] is False
    assert rows[0]["next_run_at"] is None


def test_schedule_tool_is_registered_and_refuses_without_user():
    import pytest

    from app import tool_executor

    spec = tool_executor.TOOLS["assistant.schedule"]
    assert spec.read_only is False
    with pytest.raises(tool_executor.ToolError):
        asyncio.run(spec.run({"action": "list"}))
