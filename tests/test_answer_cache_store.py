"""الصف اللي بيتخزن والصف اللي يتحصل: قواعد §3 و§5.1 كتستات.

المرحلة دي مابتخدمش حد: `MODE` في shadow، و`lookup` بترجّع None طول ما
الوضع مش serve. اللي بيتست هنا هو المنطق نفسه.
"""

import pytest
from sqlalchemy import text

from app.brain import answer_cache

SETUP = [
    "CREATE TABLE IF NOT EXISTS public.kemet_answer_cache (id BIGSERIAL PRIMARY KEY, question_norm TEXT NOT NULL, question_key TEXT NOT NULL UNIQUE, answer TEXT NOT NULL DEFAULT '', status TEXT NOT NULL DEFAULT '', book TEXT NOT NULL DEFAULT '', page INTEGER, subject TEXT NOT NULL DEFAULT '', owner_id UUID, person_specific BOOLEAN NOT NULL DEFAULT false, volatile BOOLEAN NOT NULL DEFAULT false, profile_sharia BOOLEAN NOT NULL DEFAULT false, profile_live BOOLEAN NOT NULL DEFAULT false, profile_mode TEXT NOT NULL DEFAULT '', corpus_version TEXT NOT NULL DEFAULT '', prompt_version TEXT NOT NULL DEFAULT '', gate_version INTEGER NOT NULL DEFAULT 0, model TEXT NOT NULL DEFAULT '', provider_class TEXT NOT NULL DEFAULT '', created_at TIMESTAMPTZ NOT NULL DEFAULT now(), last_served_at TIMESTAMPTZ, hit_count INTEGER NOT NULL DEFAULT 0)",
]

QUESTION = "إيه عاصمة أستراليا؟"


async def _setup(db_session_factory):
    async with db_session_factory() as session:
        for statement in SETUP:
            await session.execute(text(statement))
        await session.execute(text("DELETE FROM public.kemet_answer_cache"))
        await session.commit()


def _row(**over):
    row = {"status": "model", "volatile": False, "profile_sharia": False,
           "profile_live": False, "profile_mode": "general",
           "person_specific": False, "owner_id": None,
           "prompt_version": answer_cache.versions.prompt_version()
           if hasattr(answer_cache, "versions") else "", "gate_version": ""}
    from app.brain import versions

    row["prompt_version"] = versions.prompt_version()
    row["gate_version"] = versions.gate_version()
    row.update(over)
    return row


PROFILE = {"sharia": False, "live": False, "mode": "general"}


def test_a_normal_answer_from_this_build_is_servable():
    assert answer_cache.row_is_servable(_row(), None, PROFILE)


def test_a_refusal_is_never_servable():
    for status in ("refused", "provider_unavailable", "name_blocked", "took_too_long"):
        assert not answer_cache.row_is_servable(_row(status=status), None, PROFILE), status


def test_a_row_from_another_build_is_not_servable():
    assert not answer_cache.row_is_servable(
        _row(gate_version="an-old-commit"), None, PROFILE)


def test_a_volatile_row_is_never_servable():
    assert not answer_cache.row_is_servable(_row(volatile=True), None, PROFILE)


def test_a_profile_mismatch_is_a_miss():
    assert not answer_cache.row_is_servable(_row(profile_mode="school"), None, PROFILE)
    assert not answer_cache.row_is_servable(_row(profile_sharia=True), None, PROFILE)


def test_another_students_memory_answer_is_a_miss():
    row = _row(person_specific=True, owner_id="11111111-1111-1111-1111-111111111111")
    assert not answer_cache.row_is_servable(row, "22222222-2222-2222-2222-222222222222", PROFILE)
    assert answer_cache.row_is_servable(row, "11111111-1111-1111-1111-111111111111", PROFILE)


def test_a_model_answer_in_a_sharia_subject_is_not_servable():
    sharia = {"sharia": True, "live": False, "mode": "school"}
    row = _row(status="model", profile_sharia=True, profile_mode="school")
    assert not answer_cache.row_is_servable(row, None, sharia)
    assert answer_cache.row_is_servable(
        _row(status="book_quote", profile_sharia=True, profile_mode="school"), None, sharia)


@pytest.mark.asyncio
async def test_a_refusal_is_not_stored_and_a_real_answer_is(db_session_factory):
    await _setup(db_session_factory)
    async with db_session_factory() as session:
        stored_refusal = await answer_cache.store(
            session, None, QUESTION, "مش عارف أجاوب", "provider_unavailable")
        stored_ok = await answer_cache.store(
            session, None, QUESTION, "كانبيرا.", "model", subject="جغرافيا")
        rows = (await session.execute(text(
            "SELECT answer, status FROM public.kemet_answer_cache"))).fetchall()
    assert stored_refusal is False
    assert stored_ok is True
    assert len(rows) == 1 and rows[0][1] == "model"


@pytest.mark.asyncio
async def test_a_live_state_question_is_never_stored(db_session_factory):
    await _setup(db_session_factory)
    async with db_session_factory() as session:
        stored = await answer_cache.store(
            session, None, "سعر الدولار بكام النهاردة؟", "٥٠ جنيه", "general")
    assert stored is False


@pytest.mark.asyncio
async def test_lookup_serves_nothing_while_the_mode_is_shadow(db_session_factory):
    await _setup(db_session_factory)
    async with db_session_factory() as session:
        await answer_cache.store(session, None, QUESTION, "كانبيرا.", "model")
        row = await answer_cache.lookup(session, None, QUESTION)
    assert answer_cache.MODE == "shadow"
    assert row is None
