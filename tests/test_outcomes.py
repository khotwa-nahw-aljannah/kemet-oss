import asyncio
import os

from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.brain import outcomes


def _run(coro):
    return asyncio.run(coro)


async def _with_session(callback):
    engine = create_async_engine(os.environ["KEMET_TEST_DATABASE_URL"])
    factory = async_sessionmaker(engine, expire_on_commit=False)
    async with factory() as session:
        await outcomes.ensure_tables(session)
        await session.execute(text("DELETE FROM public.kemet_outcomes WHERE user_id LIKE 'out-%'"))
        await session.commit()
        try:
            return await callback(session)
        finally:
            await session.execute(text("DELETE FROM public.kemet_outcomes WHERE user_id LIKE 'out-%'"))
            await session.commit()
            await engine.dispose()


def test_open_outcome_stays_open():
    async def check(session):
        await outcomes.open_outcome(session, user_id="out-1", title="تسليم بحث الفقه",
                                    owner="user")
        return await outcomes.open_list(session, "out-1")

    rows = _run(_with_session(check))
    assert len(rows) == 1
    assert rows[0]["owner"] == "user"
    assert rows[0]["state"] == "open"


def test_closing_removes_it_from_open_list():
    async def check(session):
        opened = await outcomes.open_outcome(session, user_id="out-2", title="حجز موعد")
        ok = await outcomes.set_state(session, "out-2", opened["id"], "done")
        return ok, await outcomes.open_list(session, "out-2")

    ok, rows = _run(_with_session(check))
    assert ok is True and rows == []


def test_due_for_check_respects_time_and_owner():
    async def check(session):
        opened = await outcomes.open_outcome(session, user_id="out-3", title="مراجعة الدرس",
                                             owner="user")
        await session.execute(
            text("UPDATE public.kemet_outcomes SET next_check_at = now() - interval '1 minute' "
                 "WHERE id = :id"), {"id": opened["id"]})
        await session.commit()
        return await outcomes.due_for_check(session)

    items = _run(_with_session(check))
    assert items and items[0]["title"] == "مراجعة الدرس"
    assert "الدور عليك" in outcomes.nudge_text(items[0])


def test_mark_nudged_pushes_next_check_forward():
    async def check(session):
        opened = await outcomes.open_outcome(session, user_id="out-4", title="متابعة")
        await session.execute(
            text("UPDATE public.kemet_outcomes SET next_check_at = now() - interval '1 minute' "
                 "WHERE id = :id"), {"id": opened["id"]})
        await session.commit()
        before = await outcomes.due_for_check(session)
        await outcomes.mark_nudged(session, opened["id"])
        after = await outcomes.due_for_check(session)
        rows = await outcomes.open_list(session, "out-4")
        return before, after, rows

    before, after, rows = _run(_with_session(check))
    assert before and not after
    assert rows[0]["nudges"] == 1


def test_invalid_owner_and_state_are_rejected():
    import pytest

    async def check(session):
        with pytest.raises(ValueError):
            await outcomes.open_outcome(session, user_id="out-5", title="x", owner="nobody")
        with pytest.raises(ValueError):
            await outcomes.set_state(session, "out-5", 1, "whatever")

    _run(_with_session(check))


def test_nudge_text_names_the_owner():
    assert "الدور عليك" in outcomes.nudge_text({"owner": "user", "title": "ت"})
    assert "أنا لسه شغال" in outcomes.nudge_text({"owner": "assistant", "title": "ت"})
    assert "من برّه" in outcomes.nudge_text({"owner": "external", "title": "ت"})


def test_second_nudge_closes_the_loop_instead_of_nagging():
    async def check(session):
        opened = await outcomes.open_outcome(session, user_id="out-6", title="مراجعة الفصل ٢",
                                             owner="user")
        first = await outcomes.mark_nudged(session, opened["id"])
        second = await outcomes.mark_nudged(session, opened["id"])
        rows = await outcomes.open_list(session, "out-6")
        due = await outcomes.due_for_check(session)
        return first, second, rows, due

    first, second, rows, due = _run(_with_session(check))
    assert first["closed"] is False
    assert second["closed"] is True
    assert "سيبتهالك" in second["note"]
    assert due == []
    assert rows and rows[0]["state"] == "waiting"


def test_source_message_is_kept():
    async def check(session):
        await outcomes.open_outcome(session, user_id="out-7", title="ت",
                                    source_message="هبعتلك الورقة بكرة")
        return await session.execute(
            text("SELECT source_message FROM public.kemet_outcomes WHERE user_id = 'out-7'"))

    row = _run(_with_session(check)).fetchone()
    assert row[0] == "هبعتلك الورقة بكرة"
