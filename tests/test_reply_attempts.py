"""سجل محاولات الرد: قفل لكل بصمة، حالات، ومفيش نص إجابة في الجدول."""

import pytest
from sqlalchemy import text

from app import reply_attempts

TABLE_SQL = """
CREATE TABLE IF NOT EXISTS public.kemet_reply_attempts (
    owner_id    UUID NOT NULL,
    fingerprint TEXT NOT NULL,
    state       TEXT NOT NULL CHECK (state IN ('in_flight', 'ok', 'failed')),
    reason      TEXT NOT NULL DEFAULT '',
    updated_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (owner_id, fingerprint)
)
"""


async def _owner(db_session_factory):
    async with db_session_factory() as session:
        await session.execute(text(TABLE_SQL))
        row = await session.execute(text(
            "INSERT INTO public.kemet_users (email, password_hash) "
            "VALUES (:email, :hash) RETURNING id"
        ), {"email": f"attempts-{__import__('uuid').uuid4()}@example.com",
            "hash": "c" * 64})
        owner = row.scalar_one()
        await session.commit()
    return owner


def setup_function():
    reply_attempts.reset()


def test_the_second_identical_request_does_not_get_the_lock():
    assert reply_attempts.acquire("u1", "نفس السؤال") is True
    assert reply_attempts.acquire("u1", "نفس السؤال") is False


def test_releasing_the_lock_lets_the_next_request_in():
    reply_attempts.acquire("u1", "نفس السؤال")
    reply_attempts.release("u1", "نفس السؤال")

    assert reply_attempts.acquire("u1", "نفس السؤال") is True


def test_two_users_do_not_block_each_other():
    assert reply_attempts.acquire("u1", "نفس السؤال") is True
    assert reply_attempts.acquire("u2", "نفس السؤال") is True


def test_a_wrong_key_is_a_deterministic_failure():
    assert reply_attempts.is_deterministic("Invalid API key provided") is True
    assert reply_attempts.is_deterministic("model not found: x") is True


def test_a_timeout_is_not_deterministic():
    assert reply_attempts.is_deterministic("read timeout after 30s") is False
    assert reply_attempts.is_deterministic("") is False


@pytest.mark.asyncio
async def test_the_ledger_records_the_state_and_no_answer_text(db_session_factory):
    owner = await _owner(db_session_factory)

    async with db_session_factory() as session:
        assert await reply_attempts.state(session, owner, "سؤال") is None
        await reply_attempts.note(session, owner, "سؤال", "in_flight")
        assert await reply_attempts.state(session, owner, "سؤال") == "in_flight"
        await reply_attempts.note(session, owner, "سؤال", "failed", "timeout")
        assert await reply_attempts.state(session, owner, "سؤال") == "failed"

        columns = await session.execute(text(
            "SELECT column_name FROM information_schema.columns "
            "WHERE table_name = 'kemet_reply_attempts'"))
        names = {row[0] for row in columns.fetchall()}

    assert "answer" not in names and "reply" not in names and "text" not in names


@pytest.mark.asyncio
async def test_an_unknown_state_is_rejected(db_session_factory):
    owner = await _owner(db_session_factory)

    async with db_session_factory() as session:
        with pytest.raises(ValueError):
            await reply_attempts.note(session, owner, "سؤال", "ok-ish")
