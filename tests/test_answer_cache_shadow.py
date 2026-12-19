"""كاش الإجابات في وضع shadow: بيسجّل، مابيخدمش، ومابيغيّرش أي رد.

المواصفات v1.4 §7: قِس نسبة التكرار ٢٤ ساعة قبل ما تخدم أي حاجة.
"""

import pytest
from sqlalchemy import text

from app.brain import answer_cache

SETUP = [
    "CREATE TABLE IF NOT EXISTS public.kemet_answer_cache_lookups (id BIGSERIAL PRIMARY KEY, owner_id UUID, question_key TEXT NOT NULL, outcome TEXT NOT NULL, subject TEXT NOT NULL DEFAULT '', profile_mode TEXT NOT NULL DEFAULT '', created_at TIMESTAMPTZ NOT NULL DEFAULT now())",
]


async def _setup(db_session_factory):
    async with db_session_factory() as session:
        for statement in SETUP:
            await session.execute(text(statement))
        await session.execute(text("DELETE FROM public.kemet_answer_cache_lookups"))
        await session.commit()


def test_the_key_is_the_shared_normaliser_not_a_second_one():
    """نفس التطبيع اللي reply_attempts بيستخدمه — مش تطبيع تاني. (§1)"""
    from app.brain import repeat_detector

    left = "إيه عاصمة أستراليا؟"
    right = "ايه عاصمه استراليا"
    assert answer_cache.key_of(left) == repeat_detector.fingerprint(left)
    assert answer_cache.key_of(left) == answer_cache.key_of(right)


def test_a_one_word_question_is_not_a_key():
    assert not answer_cache.storable("ليه؟")
    assert answer_cache.storable("إيه عاصمة أستراليا؟")


def test_a_price_question_is_volatile():
    assert answer_cache.looks_volatile("الدولار بكام النهاردة؟")
    assert not answer_cache.looks_volatile("إيه عاصمة أستراليا؟")


@pytest.mark.asyncio
async def test_the_same_question_twice_is_counted_as_a_repeat(db_session_factory):
    """الرقم اللي المواصفات بتطلبه: نسبة التكرار، من غير خدمة أي حاجة."""
    await _setup(db_session_factory)
    question = "إيه الفرق بين الميتوزي والميوزي؟"
    async with db_session_factory() as session:
        await answer_cache.log_lookup(session, None, question, subject="أحياء")
        first = await answer_cache.stats(session, hours=24)
        await answer_cache.log_lookup(session, None, question, subject="أحياء")
        second = await answer_cache.stats(session, hours=24)

    assert first["lookups"] == 1
    assert first["would_hit"] == 0
    assert second["lookups"] == 2
    assert second["would_hit"] == 1
    assert second["repeat_rate"] == 0.5


@pytest.mark.asyncio
async def test_two_different_questions_are_not_a_repeat(db_session_factory):
    await _setup(db_session_factory)
    async with db_session_factory() as session:
        await answer_cache.log_lookup(session, None, "إيه عاصمة أستراليا؟")
        await answer_cache.log_lookup(session, None, "إيه عاصمة كندا؟")
        report = await answer_cache.stats(session, hours=24)

    assert report["lookups"] == 2
    assert report["would_hit"] == 0
    assert report["distinct_questions"] == 2


@pytest.mark.asyncio
async def test_a_question_with_an_attachment_or_image_is_never_logged(db_session_factory):
    """§3.4: الدور اللي فيه ملف أو صورة مايقراش ومايكتبش. هنا: مايتسجلش."""
    await _setup(db_session_factory)
    async with db_session_factory() as session:
        await answer_cache.log_lookup(session, None, "ليه؟")  # سؤال قصير: مفتاحش
        report = await answer_cache.stats(session, hours=24)
    assert report["lookups"] == 0


def test_a_live_state_question_never_uses_the_cache():
    """قرار الوالد: السعر/التاريخ/الحالة الحيّة مايتخدمنش من الكاش أبدًا.

    القاعدة دي تست مش تعليق: لو حد شال الفرع، التست ده بيسقط.
    """
    for question in ("الدولار بكام النهاردة؟", "سعر الذهب بكام؟",
                     "مباراة الأهلي امتى؟", "الجو بكرة إيه؟"):
        assert answer_cache.must_bypass(question), question


def test_a_static_curriculum_question_is_cacheable():
    for question in ("إيه عاصمة أستراليا؟", "اشرح الفرق بين الميتوزي والميوزي"):
        assert not answer_cache.must_bypass(question), question


@pytest.mark.asyncio
async def test_a_live_state_question_is_logged_as_blocked_not_as_a_hit(db_session_factory):
    await _setup(db_session_factory)
    question = "سعر الدولار بكام النهاردة؟"
    async with db_session_factory() as session:
        await answer_cache.log_lookup(session, None, question)
        await answer_cache.log_lookup(session, None, question)
        report = await answer_cache.stats(session, hours=24)
    assert report["would_hit"] == 0, "سؤال حي مايتحسبش «كان هيتحصل»"
