"""تسخين عدّاد الكلمات: مرة واحدة، وفي الخلفية، ومابيخدمش حد.

١٧ ديسمبر ٢٠٢٦: القياس على دُفعة عشر أسئلة — الكلمات المحفوظة ٢٤٨–٦٧٥ مللي،
وأي سؤال بكلمات جديدة ٣٫٨–٧٫٣ ثانية. التسخين بيمسح الكوربس مرة واحدة
(`ts_stat`) ويكتب النتيجة، فأول طالب مايدفعش تمن كلمات الكوربس كلها.
"""

import pytest
from sqlalchemy import text

from app.brain import term_warm

SETUP = [
    "CREATE TABLE IF NOT EXISTS public.kemet_documents (chunk_id BIGSERIAL PRIMARY KEY, doc_id TEXT NOT NULL, page INTEGER NOT NULL DEFAULT 1, heading TEXT NOT NULL DEFAULT '', body TEXT NOT NULL, tsv tsvector GENERATED ALWAYS AS (to_tsvector('simple', body)) STORED, internal_test BOOLEAN NOT NULL DEFAULT false, source_name TEXT NOT NULL DEFAULT '')",
    "CREATE TABLE IF NOT EXISTS public.kemet_term_df (term TEXT PRIMARY KEY, doc_count INTEGER NOT NULL, computed_at TIMESTAMPTZ NOT NULL DEFAULT now())",
]


async def _setup(db_session_factory):
    async with db_session_factory() as session:
        for statement in SETUP:
            await session.execute(text(statement))
        await session.execute(text("DELETE FROM public.kemet_documents"))
        await session.execute(text("DELETE FROM public.kemet_term_df"))
        await session.execute(text(
            "INSERT INTO public.kemet_documents (doc_id, page, heading, body) VALUES "
            "('book-text:a_1_1', 1, 'نحو', 'المبتدأ والخبر'),"
            "('book-text:a_2_1', 1, 'نحو', 'المبتدأ والفاعل')"))
        await session.commit()


@pytest.mark.asyncio
async def test_the_warm_pass_fills_the_table_from_one_scan(db_session_factory):
    await _setup(db_session_factory)
    async with db_session_factory() as session:
        written = await term_warm.warm(session)
        rows = (await session.execute(text(
            "SELECT term, doc_count FROM public.kemet_term_df ORDER BY term"))).fetchall()
    assert written >= 2
    terms = {str(row[0]): int(row[1]) for row in rows}
    assert terms.get("المبتدأ") == 2, "المبتدأ في مقطعين"
    # `simple` بيسيب واو العطف جزء من الكلمة، فالمحفوظ «والخبر» مش «الخبر».
    # ده مقصود: التسخين بيكتب أشكال الكوربس، والكلمة اللي مش موجودة بتتحسب
    # وقت الطلب زي الأول.
    assert terms.get("والخبر") == 1


@pytest.mark.asyncio
async def test_an_empty_table_is_stale_and_a_fresh_one_is_not(db_session_factory):
    await _setup(db_session_factory)
    async with db_session_factory() as session:
        assert await term_warm._stale(session) is True
        await term_warm.warm(session)
        assert await term_warm._stale(session) is False


@pytest.mark.asyncio
async def test_the_warm_pass_does_not_run_twice_in_a_process(db_session_factory):
    await _setup(db_session_factory)
    term_warm._done = False
    term_warm._warming = False
    await term_warm.warm_if_stale(db_session_factory)
    async with db_session_factory() as session:
        first = int((await session.execute(text(
            "SELECT count(*) FROM public.kemet_term_df"))).scalar() or 0)
    assert first > 0
    # مرة تانية في نفس العملية: مابيعيدش الشغل
    await term_warm.warm_if_stale(db_session_factory)
    assert term_warm._done is True
