"""الأذرع اللي ليكسيمها مش في الكوربس بتتشال قبل بناء استعلام الترتيب.

١٨ ديسمبر ٢٠٢٦: خطة الاستعلام على الكوربس الحقيقي (٤٣٤٣٩ مقطع) كانت
Seq Scan على الجدول كله لكل سؤال، وفهرس الـGIN على `tsv` مايتستخدمش خالص،
لأن الـtsquery OR على ٩٦–٥٢٨ ليكسيم، والمخطِّط بيدي كل ليكسيم مالوش إحصائية
٠٫٢٪، فالـ٢٢٨ ذراع يجمعوا ٤٦٪ من الجدول ويقدّر ٢٠٢٦٠ صف مطابق بدل ٨٧٧.

الذراع اللي مش في الكوربس بيطابق صفر صف، فشيله مايغيّرش نتيجة ولا ترتيب.
التستات هنا بتقيس الاتنين: إن الشيل بيحصل، وإن النتيجة **نفسها** قبل وبعد.
"""

import pytest
from sqlalchemy import text

from app.brain import retrieval, term_warm

SETUP = [
    "CREATE TABLE IF NOT EXISTS public.kemet_documents (chunk_id BIGSERIAL PRIMARY KEY, doc_id TEXT NOT NULL, page INTEGER NOT NULL DEFAULT 1, heading TEXT NOT NULL DEFAULT '', body TEXT NOT NULL, tsv tsvector GENERATED ALWAYS AS (to_tsvector('simple', body)) STORED, internal_test BOOLEAN NOT NULL DEFAULT false, source_name TEXT NOT NULL DEFAULT '')",
    "CREATE INDEX IF NOT EXISTS kemet_documents_tsv_idx ON public.kemet_documents USING GIN (tsv)",
    "CREATE TABLE IF NOT EXISTS public.kemet_term_df (term TEXT PRIMARY KEY, doc_count INTEGER NOT NULL, computed_at TIMESTAMPTZ NOT NULL DEFAULT now())",
    "CREATE TABLE IF NOT EXISTS public.kemet_content_version (name TEXT PRIMARY KEY, version TEXT NOT NULL, updated_at TIMESTAMPTZ NOT NULL DEFAULT now())",
]

BODIES = [
    ("book-text:chem_1_1", 1, "كيمياء", "الرابطة التساهمية تنشأ من مشاركة الإلكترونات بين ذرتين."),
    ("book-text:chem_2_1", 2, "كيمياء", "الرابطة الأيونية تنشأ من انتقال الإلكترونات بين ذرتين."),
    ("book-text:bio_1_1", 1, "أحياء", "الميتوزي انقسام الخلية الجسمية والميوزي انقسام الخلية التناسلية."),
]


async def _setup(db_session_factory):
    async with db_session_factory() as session:
        for statement in SETUP:
            await session.execute(text(statement))
        await session.execute(text("DELETE FROM public.kemet_documents"))
        await session.execute(text("DELETE FROM public.kemet_term_df"))
        await session.execute(text("DELETE FROM public.kemet_content_version"))
        for doc_id, page, heading, body in BODIES:
            await session.execute(
                text(
                    "INSERT INTO public.kemet_documents (doc_id, page, heading, body) "
                    "VALUES (:d, :p, :h, :b)"
                ),
                {"d": doc_id, "p": page, "h": heading, "b": body},
            )
        await session.execute(text(
            "INSERT INTO public.kemet_content_version (name, version) "
            "VALUES ('lesson_chunks', 'v-test')"))
        await session.commit()


async def _warm_vocabulary(db_session_factory):
    """فوكابلاري حقيقي من الكوربس اللي في التست، مربوط بإصدار المحتوى."""
    async with db_session_factory() as session:
        await term_warm.warm(session)


def _reset_caches():
    retrieval._DF_CACHE.clear()
    retrieval._TOTAL_ROWS = None


@pytest.mark.asyncio
async def test_phantom_arms_are_dropped_and_real_ones_kept(db_session_factory):
    await _setup(db_session_factory)
    await _warm_vocabulary(db_session_factory)
    arms = ["التساهمية", "التساهميه", "بالتساهميه", "ززززززز", "قوقو"]
    async with db_session_factory() as session:
        kept = await retrieval.known_arms(session, arms)
    assert kept, "الذرع الحقيقية لازم تفضل"
    assert "ززززززز" not in kept and "قوقو" not in kept
    assert [arm for arm in arms if arm in kept] == kept, "الترتيب بيتحفظ"


@pytest.mark.asyncio
async def test_without_a_matching_vocabulary_nothing_is_dropped(db_session_factory):
    """إصدار المحتوى اتغيّر والفوكابلاري لسه قديم = نستخدم الأذرع كلها."""
    await _setup(db_session_factory)
    await _warm_vocabulary(db_session_factory)
    async with db_session_factory() as session:
        await session.execute(text(
            "UPDATE public.kemet_content_version SET version = 'v-newer' "
            "WHERE name = 'lesson_chunks'"))
        await session.commit()
        kept = await retrieval.known_arms(session, ["التساهمية", "ززززززز"])
    assert kept is None


@pytest.mark.asyncio
async def test_an_old_vocabulary_does_not_filter(db_session_factory):
    await _setup(db_session_factory)
    await _warm_vocabulary(db_session_factory)
    async with db_session_factory() as session:
        await session.execute(text(
            "UPDATE public.kemet_term_df "
            "SET computed_at = now() - make_interval(hours => 72)"))
        await session.commit()
        kept = await retrieval.known_arms(session, ["التساهمية", "ززززززز"])
    assert kept is None


@pytest.mark.asyncio
async def test_search_returns_the_same_hits_with_and_without_the_vocabulary(
        db_session_factory):
    """الشيل مايغيّرش الصفوف ولا ترتيبها — ده الشرط اللي بيسمح بالشحن."""
    await _setup(db_session_factory)
    await _warm_vocabulary(db_session_factory)
    question = "إيه الفرق بين الرابطة التساهمية والأيونية؟"
    _reset_caches()
    async with db_session_factory() as session:
        filtered = await retrieval.search(session, question, k=5)
    _reset_caches()
    async with db_session_factory() as session:
        # إصدار مختلف = الفلترة متوقفة = سلوك ما قبل التغيير
        await session.execute(text(
            "UPDATE public.kemet_content_version SET version = 'v-off' "
            "WHERE name = 'lesson_chunks'"))
        await session.commit()
        unfiltered = await retrieval.search(session, question, k=5)
    assert filtered, "الفلترة مارجّعتش حاجة"
    key = lambda rows: [(r["doc_id"], r["page"], round(float(r["rank"]), 9)) for r in rows]
    assert key(filtered) == key(unfiltered)


@pytest.mark.asyncio
async def test_a_missing_vocabulary_table_does_not_break_search(db_session_factory):
    await _setup(db_session_factory)
    async with db_session_factory() as session:
        await session.execute(text("DROP TABLE IF EXISTS public.kemet_term_df"))
        await session.commit()
    _reset_caches()
    async with db_session_factory() as session:
        hits = await retrieval.search(session, "الرابطة التساهمية", k=5)
    assert hits, "من غير جدول العدادات البحث لازم يفضل شغال"
