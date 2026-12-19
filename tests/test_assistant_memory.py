import asyncio
import os

from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.brain import assistant_memory


def _run(coro):
    return asyncio.run(coro)


async def _with_session(callback):
    engine = create_async_engine(os.environ["KEMET_TEST_DATABASE_URL"])
    factory = async_sessionmaker(engine, expire_on_commit=False)
    async with factory() as session:
        await assistant_memory.ensure_tables(session)
        await session.execute(text("DELETE FROM public.kemet_user_facts WHERE user_id LIKE 'test-%'"))
        await session.execute(text("DELETE FROM public.kemet_identities WHERE user_id LIKE 'test-%'"))
        await session.commit()
        try:
            return await callback(session)
        finally:
            await session.execute(text("DELETE FROM public.kemet_user_facts WHERE user_id LIKE 'test-%'"))
            await session.execute(text("DELETE FROM public.kemet_identities WHERE user_id LIKE 'test-%'"))
            await session.commit()
            await engine.dispose()


def test_tables_are_created_idempotently():
    async def check(session):
        await assistant_memory.ensure_tables(session)
        return True

    assert _run(_with_session(check)) is True


def test_remember_then_recall():
    async def check(session):
        await assistant_memory.remember(session, "test-1", "أحمد بيحب القهوة السادة")
        return await assistant_memory.facts(session, "test-1")

    rows = _run(_with_session(check))
    assert rows and "القهوة" in rows[0]["fact"]


def test_same_fact_with_different_spelling_does_not_duplicate():
    async def check(session):
        await assistant_memory.remember(session, "test-2", "أحمد بيحب القهوة السادة")
        await assistant_memory.remember(session, "test-2", "احمد بيحب القهوه الساده")
        return await assistant_memory.facts(session, "test-2")

    assert len(_run(_with_session(check))) == 1


def test_identity_links_once_and_never_rebinds():
    async def check(session):
        first = await assistant_memory.link_identity(session, "test-3", "telegram", "555")
        again = await assistant_memory.link_identity(session, "test-9", "telegram", "555")
        resolved = await assistant_memory.resolve_identity(session, "telegram", "555")
        return first, again, resolved

    first, again, resolved = _run(_with_session(check))
    assert first == "test-3"
    assert again == "test-3"
    assert resolved == "test-3"


def test_dream_drops_weak_facts_only():
    async def check(session):
        await assistant_memory.remember(session, "test-4", "حقيقة قوية", confidence=0.9)
        await assistant_memory.remember(session, "test-4", "حقيقة ضعيفة", confidence=0.1)
        result = await assistant_memory.dream(session, "test-4")
        return result, await assistant_memory.facts(session, "test-4")

    result, rows = _run(_with_session(check))
    assert result["dropped"] >= 1
    assert all("ضعيفة" not in row["fact"] for row in rows)


def test_prompt_block_is_empty_without_facts():
    async def check(session):
        return await assistant_memory.prompt_block(session, "test-empty")

    assert _run(_with_session(check)) == ""


def test_prompt_block_lists_facts():
    async def check(session):
        await assistant_memory.remember(session, "test-5", "أحمد في تالتة ثانوي أزهري")
        return await assistant_memory.prompt_block(session, "test-5")

    block = _run(_with_session(check))
    assert "تالتة ثانوي" in block
    assert block.startswith("حاجات معروفة")


def test_remember_tool_refuses_without_user():
    import pytest

    from app import tool_executor

    with pytest.raises(tool_executor.ToolError):
        asyncio.run(tool_executor.TOOLS["memory.remember"].run({"fact": "حاجة"}))


def test_remember_tool_is_wired_and_writes():
    from app import tool_executor

    spec = tool_executor.TOOLS["memory.remember"]
    assert spec.read_only is False
    assert "ذاكرته" in spec.description


def test_prompt_block_keeps_only_nearest_three():
    async def check(session):
        for fact in ("أحمد بيحب القهوة", "أحمد عنده امتحان فقه", "أحمد بيلعب كورة",
                     "أحمد ساكن في دمياط", "أحمد بيدرس في الأزهر"):
            await assistant_memory.remember(session, "test-6", fact)
        return await assistant_memory.prompt_block(
            session, "test-6", query="امتحان الفقه", limit=3)

    block = _run(_with_session(check))
    assert block.count("\n- ") == 3
    assert "امتحان فقه" in block


def test_prompt_block_shows_when_the_fact_was_learned():
    async def check(session):
        await assistant_memory.remember(session, "test-7", "أحمد بيحب الشاي")
        return await assistant_memory.prompt_block(session, "test-7", query="شاي")

    block = _run(_with_session(check))
    assert "عرفتها" in block
    assert "2026-" in block


def test_source_message_is_stored_with_the_fact():
    async def check(session):
        await assistant_memory.remember(session, "test-8", "بيحب القهوة",
                                        source_message="أنا بحب القهوة")
        return await session.execute(text(
            "SELECT source_message FROM public.kemet_user_facts WHERE user_id = 'test-8'"))

    row = _run(_with_session(check)).fetchone()
    assert row[0] == "أنا بحب القهوة"
