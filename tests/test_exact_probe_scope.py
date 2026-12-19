"""المطابقة الحرفية بتدوّر في نص المنهج بس، مش في كل الجدول.

١٧ ديسمبر ٢٠٢٦: `body LIKE '%…%'` كان بيمشي على ٤٦٨٢٥ صف / ١٣١ ميجا كل سؤال
(٠٫٢–١٫٨ث)، وفهرس trgm اتشال قبل كده عشان المساحة. المطابقة الحرفية اتعملت
عشان سؤال موجود حرفيًا في البنك، والبنك هو `curriculum-text:` — فبنحدّدها بيه
والـbtree بتاع doc_id بيخدمها.
"""

import pytest
from sqlalchemy import text

from app.brain import retrieval

SETUP = [
    "CREATE TABLE IF NOT EXISTS public.kemet_documents (chunk_id BIGSERIAL PRIMARY KEY, doc_id TEXT NOT NULL, page INTEGER NOT NULL DEFAULT 1, heading TEXT NOT NULL DEFAULT '', body TEXT NOT NULL, tsv tsvector GENERATED ALWAYS AS (to_tsvector('simple', body)) STORED)",
    "CREATE INDEX IF NOT EXISTS kemet_documents_tsv_idx ON public.kemet_documents USING GIN (tsv)",
    "CREATE INDEX IF NOT EXISTS kemet_documents_doc_idx ON public.kemet_documents (doc_id)",
]

QUESTION = "السؤال: مين فاز بكأس العالم ٢٠٢٢؟"


async def _setup(db_session_factory):
    async with db_session_factory() as session:
        for statement in SETUP:
            await session.execute(text(statement))
        await session.execute(text("DELETE FROM public.kemet_documents"))
        await session.commit()


@pytest.mark.asyncio
async def test_a_verbatim_question_in_the_bank_is_found(db_session_factory):
    await _setup(db_session_factory)
    async with db_session_factory() as session:
        await session.execute(text(
            "INSERT INTO public.kemet_documents (doc_id, page, heading, body) "
            "VALUES ('curriculum-text:history', 1, 'تاريخ', :body)"),
            {"body": QUESTION})
        await session.commit()
        rows = await retrieval._exact_probe(session, "مين فاز بكأس العالم", 3)

    assert rows, "السؤال الحرفي في البنك لازم يتلاقى"
    assert rows[0][0] == "curriculum-text:history"


@pytest.mark.asyncio
async def test_the_same_text_outside_the_bank_is_not_probed(db_session_factory):
    await _setup(db_session_factory)
    async with db_session_factory() as session:
        await session.execute(text(
            "INSERT INTO public.kemet_documents (doc_id, page, heading, body) "
            "VALUES ('book-text:history_12_1', 1, 'تاريخ', :body)"),
            {"body": QUESTION})
        await session.execute(text(
            "INSERT INTO public.kemet_documents (doc_id, page, heading, body) "
            "VALUES ('curriculum:history', 1, 'فهرس', :body)"),
            {"body": QUESTION})
        await session.commit()
        rows = await retrieval._exact_probe(session, "مين فاز بكأس العالم", 3)

    assert rows == [], "البحث الحرفي مقصور على نص المنهج، مش صفحات الكتب ولا الفهرس"


@pytest.mark.asyncio
async def test_search_still_answers_a_question_that_lives_in_the_bank(db_session_factory):
    await _setup(db_session_factory)
    async with db_session_factory() as session:
        await session.execute(text(
            "INSERT INTO public.kemet_documents (doc_id, page, heading, body) "
            "VALUES ('curriculum-text:history', 1, 'تاريخ', :body)"),
            {"body": QUESTION + " الإجابة: الأرجنتين."})
        await session.commit()
        hits = await retrieval.search(session, "مين فاز بكأس العالم ٢٠٢٢؟")

    assert hits, "سؤال البنك الحرفي لسه بيتلاقى بعد تضييق البحث"
    assert hits[0]["doc_id"] == "curriculum-text:history"
