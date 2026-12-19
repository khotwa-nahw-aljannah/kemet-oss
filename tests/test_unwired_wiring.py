"""الدوال اللي كانت مكتوبة ومش موصولة: إثبات إنها بتتنادى فعلًا من مسار حقيقي."""

import asyncio
import os

import pytest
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
        await session.execute(text("DELETE FROM public.kemet_user_facts WHERE user_id LIKE 'uw-%'"))
        await session.commit()
        try:
            return await callback(session)
        finally:
            await session.execute(text("DELETE FROM public.kemet_user_facts WHERE user_id LIKE 'uw-%'"))
            await session.commit()
            await engine.dispose()


def test_confidence_flag_is_called_from_the_memory_prompt_block(monkeypatch):
    """مش بس موجودة: لازم تتنادى وقت بناء بلوك الذاكرة، والأثر يبان في النص."""
    from kemet_ext import archive_export

    calls = []
    original = archive_export.confidence_flag

    def spy(confirmed):
        calls.append(confirmed)
        return original(confirmed)

    monkeypatch.setattr(archive_export, "confidence_flag", spy)

    async def check(session):
        await assistant_memory.remember(session, "uw-1", "بيحب الشاي الأخضر",
                                        confidence=0.95)
        await assistant_memory.remember(session, "uw-1", "بيدرس النحو",
                                        confidence=0.5)
        return await assistant_memory.prompt_block(session, "uw-1", "الشاي")

    block = _run(_with_session(check))
    assert calls, "confidence_flag ماتنادتش من مسار الذاكرة"
    assert "مؤكدة" in block or "تحتاج مراجعة" in block
    assert block.count("·") >= 1


def test_a_low_confidence_fact_is_labelled_for_review():
    async def check(session):
        await assistant_memory.remember(session, "uw-2", "بيدرس النحو", confidence=0.5)
        return await assistant_memory.prompt_block(session, "uw-2", "النحو")

    block = _run(_with_session(check))
    assert "تحتاج مراجعة" in block


def test_a_confident_fact_is_labelled_confirmed():
    async def check(session):
        await assistant_memory.remember(session, "uw-3", "بيدرس الفقه", confidence=0.95)
        return await assistant_memory.prompt_block(session, "uw-3", "الفقه")

    block = _run(_with_session(check))
    assert "مؤكدة" in block


def test_strip_internal_errors_is_already_covered_by_the_live_reply_guard():
    """مكررة: reply_guard.sanitize بيشيل نفس التفاصيل اللي الدالة دي بتكشفها."""
    from app.brain import reply_guard
    from kemet_ext.archive_export import strip_internal_errors

    sample = ('وقع خطأ: Traceback (most recent call last): File "x.py", line 3, '
              "in <module> sqlalchemy.Exception 0xdeadbeef")
    assert strip_internal_errors(sample)["ok"] is False      # الدالة بتكشفها
    cleaned = reply_guard.sanitize(sample)["text"]
    assert "Traceback" not in cleaned and "sqlalchemy" not in cleaned
    assert "0xdeadbeef" not in cleaned


def test_clear_spoken_question_matches_the_live_clarifying_question():
    """مكررة: نفس الحكم على سؤال ناقص ونفس السكوت على سؤال كامل."""
    from app.question_guard import clarifying_question
    from kemet_ext.transcript_quality import clear_spoken_question

    assert clear_spoken_question("اشرح")["need_clarify"] is True
    assert clarifying_question("اشرح") is not None

    full = "اشرحلي الرابطة التساهمية في الماء"
    assert clear_spoken_question(full, has_subject=True, has_demand=True)["ok"] is True
    assert clarifying_question(full) is None
