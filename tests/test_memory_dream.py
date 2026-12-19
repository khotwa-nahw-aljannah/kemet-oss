import asyncio
import os

from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app import memory_dream
from app.brain import assistant_memory


def _run(coro):
    return asyncio.run(coro)


async def _with_session(callback):
    engine = create_async_engine(os.environ["KEMET_TEST_DATABASE_URL"])
    factory = async_sessionmaker(engine, expire_on_commit=False)
    async with factory() as session:
        await assistant_memory.ensure_tables(session)
        await session.execute(text("DELETE FROM public.kemet_user_facts WHERE user_id LIKE 'dream-%'"))
        await session.commit()
        try:
            return await callback(session)
        finally:
            await session.execute(text("DELETE FROM public.kemet_user_facts WHERE user_id LIKE 'dream-%'"))
            await session.commit()
            await engine.dispose()


def test_dream_pass_drops_weak_and_writes_a_summary():
    async def check(session):
        await assistant_memory.remember(session, "dream-1", "بيحب القهوة", confidence=0.9)
        await assistant_memory.remember(session, "dream-1", "حقيقة مش مؤكدة", confidence=0.1)
        summary = await memory_dream.run_once(session)
        rows = await assistant_memory.facts(session, "dream-1")
        stored = await session.execute(text(
            "SELECT count(*) FROM public.kemet_session_summaries WHERE user_id = 'dream-1'"))
        return summary, rows, stored.scalar()

    summary, rows, stored = _run(_with_session(check))
    assert summary["dropped"] >= 1
    assert all("مش مؤكدة" not in row["fact"] for row in rows)
    assert stored >= 1


def test_dream_is_idempotent_for_a_clean_memory():
    async def check(session):
        await assistant_memory.remember(session, "dream-2", "بيحب الشاي", confidence=0.9)
        first = await memory_dream.run_once(session)
        second = await memory_dream.run_once(session)
        return first, second

    first, second = _run(_with_session(check))
    assert first["dropped"] == 0 and second["dropped"] == 0


def test_dream_can_be_disabled(monkeypatch):
    monkeypatch.setenv("KEMET_MEMORY_DREAM", "0")
    assert memory_dream.enabled() is False
    assert memory_dream.start() is None
