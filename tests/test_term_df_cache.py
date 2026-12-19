"""عدّاد تكرار الكلمة بيتحفظ، فالنشر مش بيعيد حسابه من الأول.

١٧ ديسمبر ٢٠٢٦: `_DF_CACHE` في ذاكرة العملية، وكل نشر بيفضّيها، فأول سؤال
بعد كل نشر كان بيعيد `count(*)` لكل كلمة. القيمة بتتغير بس لما الكوربس
يتغير، فبتتحفظ في `kemet_term_df`.
"""

import pytest
from sqlalchemy import text

from app.brain import retrieval

SETUP = [
    "CREATE TABLE IF NOT EXISTS public.kemet_documents (chunk_id BIGSERIAL PRIMARY KEY, doc_id TEXT NOT NULL, page INTEGER NOT NULL DEFAULT 1, heading TEXT NOT NULL DEFAULT '', body TEXT NOT NULL, tsv tsvector GENERATED ALWAYS AS (to_tsvector('simple', body)) STORED, internal_test BOOLEAN NOT NULL DEFAULT false, source_name TEXT NOT NULL DEFAULT '')",
    "CREATE INDEX IF NOT EXISTS kemet_documents_tsv_idx ON public.kemet_documents USING GIN (tsv)",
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
            "('book-text:a_1_1', 1, 'نحو', 'المبتدأ والخبر في الجملة الاسمية'),"
            "('book-text:a_2_1', 1, 'نحو', 'الفاعل والمفعول به في الجملة الفعلية')"))
        await session.commit()


@pytest.mark.asyncio
async def test_the_counts_are_written_and_then_read_back(db_session_factory):
    await _setup(db_session_factory)
    retrieval._DF_CACHE.clear()
    retrieval._TOTAL_ROWS = None
    async with db_session_factory() as session:
        await retrieval._drop_common_terms(session, ["المبتدا", "الخبر"], False)
        rows = (await session.execute(text(
            "SELECT term, doc_count FROM public.kemet_term_df ORDER BY term"))).fetchall()
    assert rows, "العدادات لازم تتحفظ"
    assert all(int(row[1]) >= 0 for row in rows)


@pytest.mark.asyncio
async def test_a_second_lookup_uses_the_stored_counts(db_session_factory):
    """بعد مسح الذاكرة (زي نشر جديد) العداد يتقرا من الجدول، مش يتحسب تاني."""
    await _setup(db_session_factory)
    retrieval._DF_CACHE.clear()
    retrieval._TOTAL_ROWS = None
    async with db_session_factory() as session:
        await retrieval._drop_common_terms(session, ["المبتدا"], False)
        stored = (await session.execute(text(
            "SELECT computed_at FROM public.kemet_term_df WHERE term = 'المبتدا'"))).scalar()
    # نحاكي نشرًا جديدًا: الذاكرة فضيت، والكوربس نفسه
    retrieval._DF_CACHE.clear()
    async with db_session_factory() as session:
        counts = await retrieval._stored_term_counts(session, ["المبتدا"])
        after = (await session.execute(text(
            "SELECT computed_at FROM public.kemet_term_df WHERE term = 'المبتدا'"))).scalar()
    assert "المبتدا" in counts
    assert after == stored, "القراءة من المحفوظ مايعيدش الحساب"
