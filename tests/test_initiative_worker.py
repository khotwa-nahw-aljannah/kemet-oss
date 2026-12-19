"""The initiative worker records what it sent, so the daily cap survives a restart."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from uuid import uuid4

import pytest
from sqlalchemy import text

from app import initiative_worker


CAIRO = timezone(timedelta(hours=2))


def at(hour: int, minute: int = 0, day: int = 14) -> datetime:
    return datetime(2026, 12, day, hour, minute, tzinfo=CAIRO)


class _Reuse:
    """A session factory that hands back the fixture's session.

    The pass opens its own sessions in production; here one connection is
    enough, and reusing it keeps the test from leaving a pooled connection
    behind for the next file in the run.
    """

    def __init__(self, session):
        self.session = session

    def __call__(self):
        session = self.session

        class _Context:
            async def __aenter__(self_inner):
                return session

            async def __aexit__(self_inner, *exc):
                return False

        return _Context()


async def owner(db_session) -> object:
    owner_id = uuid4()
    await db_session.execute(
        text("INSERT INTO kemet_users (id) VALUES (:id)"), {"id": owner_id}
    )
    await db_session.commit()
    return owner_id


async def test_the_first_suggestion_of_the_day_is_allowed_and_recorded(db_session):
    person = await owner(db_session)
    verdict = await initiative_worker.decide(
        db_session, person, now=at(15), text_planned="جرّب مراجعة الدرس"
    )
    assert verdict == {"allowed": True, "reason": "ok"}

    state = await initiative_worker.load_state(db_session, person)
    assert state.sent_count == 1
    assert state.sent_on is not None
    assert state.recent_texts == ("جرّب مراجعة الدرس",)


async def test_a_second_suggestion_the_same_day_is_capped(db_session):
    person = await owner(db_session)
    await initiative_worker.decide(db_session, person, now=at(15), text_planned="أول")
    second = await initiative_worker.decide(
        db_session, person, now=at(18), text_planned="تاني"
    )
    assert second == {"allowed": False, "reason": "daily_cap"}


async def test_the_next_day_starts_clean(db_session):
    person = await owner(db_session)
    await initiative_worker.decide(db_session, person, now=at(15, day=14), text_planned="أول")
    tomorrow = await initiative_worker.decide(
        db_session, person, now=at(15, day=15), text_planned="جديد"
    )
    assert tomorrow["allowed"] is True


async def test_night_is_refused_before_anything_is_written(db_session):
    person = await owner(db_session)
    verdict = await initiative_worker.decide(db_session, person, now=at(23), text_planned="ليل")
    assert verdict == {"allowed": False, "reason": "quiet_hours"}
    assert (await initiative_worker.load_state(db_session, person)).sent_count == 0


async def test_the_same_suggestion_is_refused_the_next_day(db_session):
    person = await owner(db_session)
    await initiative_worker.decide(
        db_session, person, now=at(15, day=14), text_planned="إجابةٌ صحيحة"
    )
    repeat = await initiative_worker.decide(
        db_session, person, now=at(15, day=15), text_planned="اجابه صحيحه"
    )
    assert repeat == {"allowed": False, "reason": "repeat"}


async def test_study_time_blocks_the_suggestion(db_session):
    person = await owner(db_session)
    verdict = await initiative_worker.decide(
        db_session, person, now=at(17), text_planned="اقتراح", study_windows=((16, 19),)
    )
    assert verdict == {"allowed": False, "reason": "study_time"}


async def test_disabled_means_no_suggestion(db_session):
    person = await owner(db_session)
    verdict = await initiative_worker.decide(
        db_session, person, now=at(15), text_planned="اقتراح", enabled=False
    )
    assert verdict == {"allowed": False, "reason": "not_enabled"}


async def test_a_pass_records_one_suggestion_per_owner_and_caps_the_second(db_session_factory, db_session):
    first = await owner(db_session)
    second = await owner(db_session)
    now = at(15)

    async def propose(owner_id):
        return "خد خمس دقايق مراجعة"

    counts = await initiative_worker.fire_due_suggestions(
        _Reuse(db_session), propose=propose, now=now
    )
    assert counts["allowed"] == 2
    again = await initiative_worker.fire_due_suggestions(
        _Reuse(db_session), propose=propose, now=at(18)
    )
    assert again["allowed"] == 0
    assert again["blocked"] == 2


async def test_a_pass_without_a_proposal_is_a_dry_run(db_session_factory, db_session):
    person = await owner(db_session)
    counts = await initiative_worker.fire_due_suggestions(_Reuse(db_session), now=at(15))
    assert counts["proposed"] == 0
    # The gate says yes, but nothing was written and nothing will be sent.
    assert counts["allowed"] == 1
    state = await initiative_worker.load_state(db_session, person)
    assert state.sent_count == 0


class _FakeClient:
    def __init__(self, reply):
        self.reply = reply
        self.calls = 0

    async def complete(self, messages):
        self.calls += 1
        return self.reply


async def test_a_suggestion_is_cleaned_before_it_is_used():
    assert initiative_worker.clean_suggestion("  خد\n خمس  دقايق ") == "خد خمس دقايق"
    assert initiative_worker.clean_suggestion("لا شيء") is None
    assert initiative_worker.clean_suggestion("") is None
    assert len(initiative_worker.clean_suggestion("ا" * 900)) == 280


async def test_no_client_means_no_suggestion():
    assert await initiative_worker.propose_for(None) is None


async def test_the_model_line_becomes_the_suggestion():
    client = _FakeClient("افتح الدرس وراجع مثالين بس.")
    assert await initiative_worker.propose_for(client) == "افتح الدرس وراجع مثالين بس."
    assert client.calls == 1


async def test_a_dead_model_gives_no_suggestion_instead_of_raising():
    class _Broken:
        async def complete(self, messages):
            raise RuntimeError("429")

    assert await initiative_worker.propose_for(_Broken()) is None
