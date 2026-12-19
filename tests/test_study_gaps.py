"""أداة study_gaps: نتيجة حقيقية من داتا فعلية — مش mock.

كل حاجة جوه `asyncio.run` واحد: محرك asyncpg مربوط بحلقة واحدة، وتقسيمه
على حلقتين بيرمي «attached to a different loop».
"""

import asyncio
import os
import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app import tool_context, tool_executor


async def _seed(session, owner):
    await session.execute(text("DELETE FROM public.kemet_curriculum"))
    await session.execute(text(
        "INSERT INTO public.kemet_curriculum "
        "(subject_id, subject_name, branch_id, branch_name, track, bank_key, bank_name, "
        " questions, keywords) VALUES "
        "('fiqh', 'الفقه', 'taharat', 'الطهارة', '', 'bk-1', 'بنك الطهارة', 10, '{}'), "
        "('fiqh', 'الفقه', 'salah', 'الصلاة', '', 'bk-2', 'بنك الصلاة', 8, '{}'), "
        "('nahw', 'النحو', 'marfooat', 'المرفوعات', '', 'bk-3', 'بنك المرفوعات', 6, '{}')"))
    old = datetime.now(timezone.utc) - timedelta(days=45)
    fresh = datetime.now(timezone.utc) - timedelta(days=2)
    for chapter, moment in (("الطهارة", old), ("الصلاة", fresh)):
        await session.execute(text(
            "INSERT INTO public.kemet_curriculum_log "
            "(owner_id, question, verdict, chapter, created_at) "
            "VALUES (:o, 'س', 'ok', :c, :t)"),
            {"o": owner, "c": chapter, "t": moment})
    await session.commit()


async def _run_case(monkeypatch, owner, payload, *, with_data=True):
    engine = create_async_engine(os.environ["KEMET_TEST_DATABASE_URL"])
    factory = async_sessionmaker(engine, expire_on_commit=False)
    import app.db as database

    monkeypatch.setattr(database, "SessionFactory", factory)
    try:
        async with factory() as session:
            if with_data:
                await _seed(session, owner)
            else:
                await session.execute(text("DELETE FROM public.kemet_curriculum"))
                await session.commit()
        tool_context.set_current(user_id=str(owner), channel="test", chat_id="t")
        return await tool_executor.execute("assistant.study_gaps", payload)
    finally:
        async with factory() as session:
            await session.execute(text(
                "DELETE FROM public.kemet_curriculum_log WHERE owner_id = :o"), {"o": owner})
            await session.execute(text("DELETE FROM public.kemet_curriculum"))
            await session.commit()
        await engine.dispose()


def test_study_gaps_returns_a_real_answer_from_real_rows(monkeypatch):
    owner = uuid.uuid4()
    result = asyncio.run(_run_case(monkeypatch, owner, {}))

    text_out = result["text"]
    # درس قديم (٤٥ يوم) لازم يبان، والحديث (يومين) لأ.
    assert "الطهارة" in text_out
    assert "الصلاة" not in text_out
    # الفرع اللي مابدأش فيه لازم يبان كمان.
    assert "المرفوعات" in text_out or "النحو" in text_out
    assert result["stale"] == ["الطهارة"]
    assert result["days"] == 21
    # الصياغة للطالب مش تقرير إحصائي.
    assert text_out.startswith("إيه اللي بقالك 21 يوم مفتحتهوش")


def test_study_gaps_respects_the_days_argument(monkeypatch):
    owner = uuid.uuid4()
    result = asyncio.run(_run_case(monkeypatch, owner, {"days": 1}))
    # بمدى يوم واحد، درس امبارح... النهاردة مفيش حاجة عدّت يوم.
    assert result["days"] == 1
    assert "الطهارة" in result["text"]


def test_study_gaps_with_no_history_says_so(monkeypatch):
    owner = uuid.uuid4()
    result = asyncio.run(_run_case(monkeypatch, owner, {"days": 30}, with_data=False))
    assert "لسه مفيش دروس مسجّلة" in result["text"]
