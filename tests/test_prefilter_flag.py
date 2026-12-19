"""الترشيح قبل الترتيب: مطفّي افتراضيًا لحد ما الجودة تتقاس."""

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
            "('curriculum-text:a', 1, 'نحو', 'شروط صحة الوضوء: النية وغسل الوجه'),"
            "('curriculum-text:b', 1, 'نحو', 'نواقض الوضوء: الخارج من السبيلين')"))
        await session.commit()


def test_the_prefilter_is_off_by_default():
    assert retrieval.PREFILTER_TERMS == 0


@pytest.mark.asyncio
async def test_turning_it_on_still_finds_the_chunk(db_session_factory):
    await _setup(db_session_factory)
    async with db_session_factory() as session:
        retrieval._DF_CACHE.clear()
        retrieval._TOTAL_ROWS = None
        retrieval.PREFILTER_TERMS = 0
        baseline = await retrieval.search(session, "شروط صحة الوضوء")
        retrieval._DF_CACHE.clear()
        retrieval.PREFILTER_TERMS = 2
        try:
            narrowed = await retrieval.search(session, "شروط صحة الوضوء")
        finally:
            retrieval.PREFILTER_TERMS = 0
    assert baseline, "المسار العادي لازم يلاقي المقطع"
    assert narrowed, "الترشيح مايشيلش كل المقاطع"
