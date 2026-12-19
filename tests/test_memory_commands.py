import asyncio
import os

from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.brain import assistant_memory, memory_commands


def _run(coro):
    return asyncio.run(coro)


async def _with_session(callback):
    engine = create_async_engine(os.environ["KEMET_TEST_DATABASE_URL"])
    factory = async_sessionmaker(engine, expire_on_commit=False)
    async with factory() as session:
        await assistant_memory.ensure_tables(session)
        await session.execute(text("DELETE FROM public.kemet_user_facts WHERE user_id LIKE 'mc-%'"))
        await session.commit()
        try:
            return await callback(session)
        finally:
            await session.execute(text("DELETE FROM public.kemet_user_facts WHERE user_id LIKE 'mc-%'"))
            await session.commit()
            await engine.dispose()


def test_parse_correct_and_forget():
    assert memory_commands.parse("صحّح: بحب القهوة → بحب الشاي")["action"] == "correct"
    assert memory_commands.parse("انسى القهوة")["action"] == "forget"
    assert memory_commands.parse("امسح من ذاكرتك القهوة")["needle"] == "القهوة"
    assert memory_commands.parse("ازيك يا كيميت") is None


def test_lam_inside_the_word_is_not_a_separator():
    """«القهوة» فيها لام — ماينفعش تتقسم عليها."""
    parsed = memory_commands.parse("صحّح: القهوة → الشاي الأخضر")
    assert parsed["old"] == "القهوة"
    assert parsed["new"] == "الشاي الأخضر"
    arrow = memory_commands.parse("صحّح: القهوة -> الشاي")
    assert (arrow["old"], arrow["new"]) == ("القهوة", "الشاي")
    assert memory_commands.parse("صحّح: القهوة ل الشاي") is None


def test_correct_replaces_the_fact():
    async def check(session):
        await assistant_memory.remember(session, "mc-1", "بيحب القهوة")
        receipt = await memory_commands.apply(
            session, "mc-1", memory_commands.parse("صحّح: القهوة → الشاي"))
        rows = await assistant_memory.facts(session, "mc-1")
        return receipt, [row["fact"] for row in rows]

    receipt, facts = _run(_with_session(check))
    assert "صحّحتها" in receipt
    assert any("الشاي" in fact for fact in facts)
    assert all("القهوة" not in fact for fact in facts)


def test_forget_reports_when_nothing_matches():
    async def check(session):
        return await memory_commands.apply(
            session, "mc-2", {"action": "forget", "needle": "الحبر السحري"})

    assert "مفيش حاجة" in _run(_with_session(check))
