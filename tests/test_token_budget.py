"""ميزانية التوكنز اليومية، سقف الدخل لكل طلب، وكاشف الحلقة."""

import pytest
from sqlalchemy import text

from app import user_budget
from app.brain import repeat_detector

TABLE_SQL = """
CREATE TABLE IF NOT EXISTS public.kemet_user_usage (
    owner_id   UUID NOT NULL,
    day        DATE NOT NULL DEFAULT CURRENT_DATE,
    used       INTEGER NOT NULL DEFAULT 0,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (owner_id, day)
)
"""


async def _owner(db_session_factory):
    async with db_session_factory() as session:
        await session.execute(text(TABLE_SQL))
        await session.execute(text(
            "ALTER TABLE public.kemet_user_usage "
            "ADD COLUMN IF NOT EXISTS tokens_in BIGINT NOT NULL DEFAULT 0"))
        await session.execute(text(
            "ALTER TABLE public.kemet_user_usage "
            "ADD COLUMN IF NOT EXISTS tokens_out BIGINT NOT NULL DEFAULT 0"))
        row = await session.execute(text(
            "INSERT INTO public.kemet_users (email, password_hash) "
            "VALUES (:email, :hash) RETURNING id"
        ), {"email": f"budget-{__import__('uuid').uuid4()}@example.com",
            "hash": "b" * 64})
        owner = row.scalar_one()
        await session.commit()
    return owner


def test_the_default_budget_is_150k(monkeypatch):
    monkeypatch.delenv("KEMET_USER_DAILY_TOKENS", raising=False)

    assert user_budget.cap_from_env() == 150_000


def test_the_budget_comes_from_the_environment(monkeypatch):
    monkeypatch.setenv("KEMET_USER_DAILY_TOKENS", "900")

    assert user_budget.cap_from_env() == 900


def test_a_broken_budget_falls_back(monkeypatch):
    monkeypatch.setenv("KEMET_USER_DAILY_TOKENS", "-5")

    assert user_budget.cap_from_env() == user_budget.DEFAULT_TOKENS


def test_the_input_cap_catches_a_huge_message(monkeypatch):
    monkeypatch.setenv("KEMET_MAX_INPUT_TOKENS", "100")

    assert user_budget.over_input_cap("ا" * 900) is True
    assert user_budget.over_input_cap("سؤال قصير") is False


@pytest.mark.asyncio
async def test_charging_reduces_the_remaining_budget(db_session_factory):
    owner = await _owner(db_session_factory)

    async with db_session_factory() as session:
        left = await user_budget.charge(session, owner, 1_000, 500, )
        assert left == user_budget.DEFAULT_TOKENS - 1_500
        again = await user_budget.charge(session, owner, 1_000, 500)
        assert again == user_budget.DEFAULT_TOKENS - 3_000


def test_three_identical_questions_in_a_row_are_a_loop():
    """المواصفة الجديدة: ٣ إصابات مش ٥ — «مش فاهم» مرتين قبلها كفاية."""
    history = [{"role": "user", "text": "مش فاهم"}] * 2

    assert repeat_detector.is_stuck(history, "مش فاهم؟") is True


def test_two_identical_questions_are_not_yet_a_loop():
    history = [{"role": "user", "text": "مش فاهم"}]

    assert repeat_detector.is_stuck(history, "مش فاهم") is False


def test_a_new_question_breaks_the_streak():
    history = [{"role": "user", "text": "مش فاهم"}] * 2

    assert repeat_detector.is_stuck(history, "اشرحلي الدرس") is False


def test_agent_replies_do_not_count_towards_the_streak():
    history = [
        {"role": "user", "text": "مش فاهم"},
        {"role": "assistant", "text": "مش فاهم"},   # رد الوكيل مش سؤال
    ]

    # سؤالين من المستخدم بس (+ رد وكيل) = مش حلقة لسه.
    assert repeat_detector.is_stuck(history, "مش فاهم") is False
