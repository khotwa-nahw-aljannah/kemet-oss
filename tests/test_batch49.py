"""دفعة الـ٤٩ (١–٣): بحث من جدول واحد، صحة الأدوات، وتصنيف المنهج."""

import pytest
from sqlalchemy import text

from app import tool_health
from app.brain import curriculum_guard, retrieval

SETUP = [
    "CREATE TABLE IF NOT EXISTS public.kemet_documents (chunk_id BIGSERIAL PRIMARY KEY, doc_id TEXT NOT NULL, page INTEGER NOT NULL DEFAULT 1, heading TEXT NOT NULL DEFAULT '', body TEXT NOT NULL, tsv tsvector GENERATED ALWAYS AS (to_tsvector('simple', body)) STORED)",
    "CREATE INDEX IF NOT EXISTS kemet_documents_tsv_idx ON public.kemet_documents USING GIN (tsv)",

    "CREATE TABLE IF NOT EXISTS public.kemet_tool_health (tool TEXT NOT NULL, ok BOOLEAN NOT NULL, error TEXT NOT NULL DEFAULT '', ran_at TIMESTAMPTZ NOT NULL DEFAULT now(), PRIMARY KEY (tool, ran_at))",
    "CREATE TABLE IF NOT EXISTS public.kemet_curriculum_log (id BIGSERIAL PRIMARY KEY, owner_id UUID, question TEXT NOT NULL, verdict TEXT NOT NULL, chapter TEXT NOT NULL DEFAULT '', confidence DOUBLE PRECISION NOT NULL DEFAULT 0, created_at TIMESTAMPTZ NOT NULL DEFAULT now())",
]


async def _setup(db_session_factory):
    async with db_session_factory() as session:
        try:
            await session.execute(text("CREATE EXTENSION IF NOT EXISTS pg_trgm"))
        except Exception:  # noqa: BLE001 — مش متاح محليًا؟ tsvector كفاية
            await session.rollback()
        for statement in SETUP:
            await session.execute(text(statement))
        await session.execute(text("DELETE FROM public.kemet_documents"))
        await session.execute(text("DELETE FROM public.kemet_tool_health"))
        await session.commit()


@pytest.mark.asyncio
async def test_ingest_splits_and_search_finds_the_right_chunk(db_session_factory):
    await _setup(db_session_factory)
    async with db_session_factory() as session:
        await retrieval.ingest(
            session, "wudu",
            "شروط صحة الوضوء: النية، وغسل الوجه، وغسل اليدين.\n\n"
            "نواقض الوضوء: الخارج من السبيلين والنوم المستغرق.",
            heading="باب الوضوء")
        hits = await retrieval.search(session, "شروط صحة الوضوء")

    assert hits
    assert "شروط" in hits[0]["body"]
    assert hits[0]["page"] == 1


@pytest.mark.asyncio
async def test_an_empty_table_refuses_instead_of_guessing(db_session_factory):
    await _setup(db_session_factory)
    async with db_session_factory() as session:
        hits = await retrieval.search(session, "سؤال ملهوش وجود")

    assert hits == []
    assert "مش لاقي" in retrieval.answer_note(hits)


def test_chunking_keeps_paragraphs_and_splits_long_ones():
    chunks = retrieval.chunk_text("ا" * 50 + "\n\n" + "ب" * 30)
    assert len(chunks) == 2
    assert len(retrieval.chunk_text("ا" * 1500)[0]["body"]) <= retrieval.CHUNK_CHARS


@pytest.mark.asyncio
async def test_tool_health_reports_and_disables_after_two_failures(db_session_factory):
    await _setup(db_session_factory)

    def good():
        return True

    def bad():
        raise RuntimeError("وقعت")

    tool_health.register("test.good", good)
    tool_health.register("test.bad", bad)
    try:
        async with db_session_factory() as session:
            first = await tool_health.report(session)
            assert "test.bad" in first["failed"]
            assert first["disabled"] == []
            second = await tool_health.report(session)
            assert "test.bad" in second["disabled"]
    finally:
        tool_health.CHECKS.pop("test.good", None)
        tool_health.CHECKS.pop("test.bad", None)


def test_the_curriculum_guard_never_rejects_when_it_is_unsure(monkeypatch):
    monkeypatch.setattr(curriculum_guard, "_chapters", lambda: {})
    decision = curriculum_guard.classify("إيه شروط صحة الوضوء؟")
    assert decision["verdict"] == "ambiguous"
    assert "عايز أتأكد" in curriculum_guard.reply_for(decision)


def test_a_chapter_match_says_inside_and_an_unknown_word_says_outside(monkeypatch):
    monkeypatch.setattr(curriculum_guard, "_chapters",
                        lambda: {"باب الوضوء": {"شروط", "صحة", "الوضوء", "غسل"}})
    inside = curriculum_guard.classify("شروط صحة الوضوء")
    outside = curriculum_guard.classify("مشتقة الدالة العكسية في التفاضل")
    assert inside["verdict"] == "inside"
    assert inside["chapter"] == "باب الوضوء"
    assert outside["verdict"] == "outside"
    assert "مش في منهجك" in curriculum_guard.reply_for(outside)
