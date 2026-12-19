"""The follow-up window: an hour for a hard case, twelve for the rest, never past 24.

Ahmed's rule: not a fixed day. A student who struggled, or who was asking a
lot, hears soon; everyone else waits half a day; nobody hears after a day.
"""

from __future__ import annotations

import json
import sys
from datetime import datetime, timedelta
from pathlib import Path
from uuid import uuid4

from sqlalchemy import text

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app import student_memory, study_followup  # noqa: E402
from tests.test_brain_drafting import identities  # noqa: F401  (fixture)

AFTERNOON = datetime(2026, 12, 11, 15, 0, tzinfo=study_followup.CAIRO)
NIGHT = datetime(2026, 12, 11, 23, 0, tzinfo=study_followup.CAIRO)


async def _student(
    session,
    *,
    peer: str,
    hours_ago: float,
    topics: dict | None = None,
    misses: dict | None = None,
    recent: list | None = None,
    asked_count: int = 1,
):
    key = student_memory.student_key("whatsapp", peer)
    anchor = AFTERNOON - timedelta(hours=hours_ago)
    await session.execute(
        text(
            "INSERT INTO public.kemet_student_memory "
            "(student_key, channel, topics, recent, misses, asked_count, "
            "followups_off, updated_at) "
            "VALUES (:key, 'whatsapp', CAST(:topics AS jsonb), CAST(:recent AS jsonb), "
            "CAST(:misses AS jsonb), :asked, false, :updated) "
            "ON CONFLICT (student_key) DO UPDATE SET topics = EXCLUDED.topics, "
            "recent = EXCLUDED.recent, misses = EXCLUDED.misses, "
            "asked_count = EXCLUDED.asked_count, updated_at = EXCLUDED.updated_at"
        ),
        {
            "key": key,
            "topics": json.dumps(topics or {"الفقه": 1}, ensure_ascii=False),
            "recent": json.dumps(recent or [], ensure_ascii=False),
            "misses": json.dumps(misses or {}, ensure_ascii=False),
            "asked": asked_count,
            "updated": anchor,
        },
    )
    await session.execute(
        text(
            "INSERT INTO public.kemet_student_addresses "
            "(student_key, channel, recipient, owner_id, connector_account_id) "
            "VALUES (:key, 'whatsapp', :peer, :owner, :account) "
            "ON CONFLICT (student_key) DO UPDATE SET recipient = EXCLUDED.recipient, "
            "owner_id = EXCLUDED.owner_id, "
            "connector_account_id = EXCLUDED.connector_account_id"
        ),
        {"key": key, "peer": peer, "owner": uuid4(), "account": uuid4()},
    )
    await session.commit()
    return key


async def _due(session, *, now=AFTERNOON):
    return await study_followup.due_students(session, now=now)


async def test_a_struggling_student_hears_at_twelve_hours(db_session_factory):
    async with db_session_factory() as session:
        await _student(
            session, peer="201000000201", hours_ago=1, misses={"إيه حكم صلاة الجماعة؟": 1}
        )
        assert len(await _due(session)) == 1


async def test_the_same_student_is_not_due_early(db_session_factory):
    async with db_session_factory() as session:
        await _student(
            session,
            peer="201000000202",
            hours_ago=0.5,
            misses={"إيه حكم صلاة الجماعة؟": 1},
        )
        assert await _due(session) == []


async def test_a_topic_asked_twice_counts_as_hard(db_session_factory):
    async with db_session_factory() as session:
        await _student(session, peer="201000000203", hours_ago=2, topics={"الفقه": 2})
        assert len(await _due(session)) == 1


async def test_a_student_asking_a_lot_hears_sooner(db_session_factory):
    recent = [
        {"q": "س١", "t": "الفقه", "at": (AFTERNOON - timedelta(hours=6)).isoformat()},
        {"q": "س٢", "t": "الفقه", "at": (AFTERNOON - timedelta(hours=4)).isoformat()},
        {"q": "س٣", "t": "الفقه", "at": (AFTERNOON - timedelta(hours=1.5)).isoformat()},
    ]
    async with db_session_factory() as session:
        await _student(
            session, peer="201000000204", hours_ago=1, recent=recent, asked_count=3
        )
        assert len(await _due(session)) == 1


async def test_a_plain_student_waits_a_full_day(db_session_factory):
    async with db_session_factory() as session:
        await _student(session, peer="201000000205", hours_ago=6, topics={"الفقه": 1})
        assert await _due(session) == []


async def test_a_plain_student_is_due_at_half_the_window(db_session_factory):
    async with db_session_factory() as session:
        await _student(session, peer="201000000206", hours_ago=12, topics={"الفقه": 1})
        assert len(await _due(session)) == 1


async def test_nobody_hears_after_a_day(db_session_factory):
    """Two signals or not, a topic that old is dropped instead of sent late."""
    async with db_session_factory() as session:
        await _student(
            session, peer="201000000207", hours_ago=25, misses={"سؤال": 1}
        )
        assert await _due(session) == []


async def test_the_window_still_stops_at_night(db_session_factory):
    async with db_session_factory() as session:
        await _student(session, peer="201000000208", hours_ago=2, topics={"الفقه": 2})
        assert await _due(session, now=NIGHT) == []


def test_the_window_numbers_are_the_ones_agreed():
    assert study_followup.MIN_HOURS_HARD == 1
    assert study_followup.MIN_HOURS_EASY == 12
    assert study_followup.MAX_HOURS == 24


def test_hours_before_sending_reads_the_signals():
    anchor = AFTERNOON
    easy = study_followup.hours_before_sending({"الفقه": 1}, {}, [], "الفقه", anchor)
    assert easy == 12
    twice = study_followup.hours_before_sending({"الفقه": 2}, {}, [], "الفقه", anchor)
    assert twice == 1
    missed = study_followup.hours_before_sending({"الفقه": 1}, {"س": 1}, [], "الفقه", anchor)
    assert missed == 1
