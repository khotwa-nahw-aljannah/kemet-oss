"""The review message: one per topic, one a day, quiet hours, and off means off."""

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

CAIRO_AFTERNOON = datetime(2026, 12, 11, 15, 0, tzinfo=study_followup.CAIRO)


async def _student(
    session,
    *,
    peer: str = "201000000101",
    topics: dict | None = None,
    hours_ago: float = 2,
    off: bool = False,
):
    key = student_memory.student_key("whatsapp", peer)
    await session.execute(
        text(
            "INSERT INTO public.kemet_student_memory "
            "(student_key, channel, topics, recent, misses, asked_count, "
            "followups_off, updated_at) "
            "VALUES (:key, 'whatsapp', CAST(:topics AS jsonb), '[]'::jsonb, "
            "'{}'::jsonb, 1, :off, :updated) "
            "ON CONFLICT (student_key) DO UPDATE SET topics = EXCLUDED.topics, "
            "followups_off = EXCLUDED.followups_off, updated_at = EXCLUDED.updated_at"
        ),
        {
            "key": key,
            "topics": json.dumps(topics or {"الفقه": 2}, ensure_ascii=False),
            "off": off,
            "updated": CAIRO_AFTERNOON - timedelta(hours=hours_ago),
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


def test_the_words_that_turn_it_off_and_on():
    assert study_followup.control("بلاش متابعة") == "off"
    assert study_followup.control("لو سمحت وقف المتابعة") == "off"
    assert study_followup.control("فعّل المتابعة") == "on"
    assert study_followup.control("إيه حد السرقة؟") is None


async def test_the_switch_is_remembered(db_session_factory):
    async with db_session_factory() as session:
        assert (
            await study_followup.apply_control(
                session, "whatsapp", "201000000102", "بلاش متابعة"
            )
            == study_followup.OPT_OUT_REPLY
        )
        row = (
            await session.execute(
                text(
                    "SELECT followups_off FROM public.kemet_student_memory "
                    "WHERE student_key = :key"
                ),
                {"key": student_memory.student_key("whatsapp", "201000000102")},
            )
        ).mappings().first()
        assert row["followups_off"] is True
        assert (
            await study_followup.apply_control(
                session, "whatsapp", "201000000102", "فعّل المتابعة"
            )
            == study_followup.OPT_IN_REPLY
        )


async def test_a_quiet_day_old_student_is_due(db_session_factory):
    async with db_session_factory() as session:
        await _student(session)
        due = await study_followup.due_students(session, now=CAIRO_AFTERNOON)
        assert len(due) == 1
        assert due[0]["topic"] == "الفقه"


async def test_someone_who_just_asked_is_not_interrupted(db_session_factory):
    async with db_session_factory() as session:
        await _student(session, peer="201000000103", hours_ago=0.5)
        assert await study_followup.due_students(session, now=CAIRO_AFTERNOON) == []


async def test_someone_gone_for_ten_days_is_left_alone(db_session_factory):
    async with db_session_factory() as session:
        await _student(session, peer="201000000104", hours_ago=24 * 10)
        assert await study_followup.due_students(session, now=CAIRO_AFTERNOON) == []


async def test_the_switch_off_keeps_it_quiet(db_session_factory):
    async with db_session_factory() as session:
        await _student(session, peer="201000000105", off=True)
        assert await study_followup.due_students(session, now=CAIRO_AFTERNOON) == []


async def test_one_message_a_day_at_most(db_session_factory):
    async with db_session_factory() as session:
        key = await _student(session, peer="201000000106")
        await session.execute(
            text(
                "INSERT INTO public.kemet_study_followups (student_key, topic, sent_at) "
                "VALUES (:key, 'التفسير', :now)"
            ),
            {"key": key, "now": CAIRO_AFTERNOON - timedelta(hours=2)},
        )
        await session.commit()
        assert await study_followup.due_students(session, now=CAIRO_AFTERNOON) == []


async def test_a_topic_already_sent_is_not_chosen_again(db_session_factory):
    async with db_session_factory() as session:
        # Thirteen hours: the topic left to send is a plain one, so it waits
        # half the window while the hard topic would have gone at one hour.
        key = await _student(
            session, peer="201000000107", topics={"الفقه": 3, "التفسير": 1}, hours_ago=13
        )
        await session.execute(
            text(
                "INSERT INTO public.kemet_study_followups (student_key, topic, sent_at) "
                "VALUES (:key, 'الفقه', :now)"
            ),
            {"key": key, "now": CAIRO_AFTERNOON - timedelta(days=2)},
        )
        await session.commit()
        due = await study_followup.due_students(session, now=CAIRO_AFTERNOON)
        assert [d["topic"] for d in due] == ["التفسير"]


async def test_nothing_is_sent_at_night(db_session_factory):
    async with db_session_factory() as session:
        await _student(session, peer="201000000108")
        night = CAIRO_AFTERNOON.replace(hour=23)
        assert await study_followup.due_students(session, now=night) == []


def test_the_review_question_comes_from_the_same_subject(monkeypatch):
    monkeypatch.setenv("KEMET_BANKS_DIR", "/downloads/banks_all")
    question = study_followup.review_question("الفقه", "seed-1")
    assert question
    assert study_followup.review_question("الفقه", "seed-1") == question
    assert study_followup.review_question("مادة مش موجودة", "seed-1") is None


def test_the_message_reads_like_the_approved_wording():
    body = study_followup._message("الفقه", "إيه حد السرقة؟")
    assert body.startswith(
        "سألت قبل كده عن الفقه. جرّب السؤال ده من نفس الباب: إيه حد السرقة؟"
    )
    assert "بلاش متابعة" in body


async def test_a_dry_run_sends_one_message_and_never_a_second(
    db_session_factory, identities, monkeypatch
):
    """End to end on a disposable database: one message, then silence."""
    from tests.test_integration_outbox_flow import seed_connector

    monkeypatch.setenv("KEMET_BANKS_DIR", "/downloads/banks_all")
    async with db_session_factory() as session:
        await seed_connector(session, identities)
        key = student_memory.student_key(
            "whatsapp", str(identities["recipient_id"])
        )
        await session.execute(
            text(
                "INSERT INTO public.kemet_student_memory "
                "(student_key, channel, topics, recent, misses, asked_count, updated_at) "
                "VALUES (:key, 'whatsapp', CAST(:topics AS jsonb), '[]'::jsonb, "
                "'{}'::jsonb, 2, :updated) "
                "ON CONFLICT (student_key) DO UPDATE SET topics = EXCLUDED.topics, "
                "updated_at = EXCLUDED.updated_at"
            ),
            {
                "key": key,
                "topics": json.dumps({"الفقه": 2}, ensure_ascii=False),
                "updated": CAIRO_AFTERNOON - timedelta(hours=2),
            },
        )
        await session.execute(
            text(
                "INSERT INTO public.kemet_student_addresses "
                "(student_key, channel, recipient, owner_id, connector_account_id) "
                "VALUES (:key, 'whatsapp', :peer, :owner, :account) "
                "ON CONFLICT (student_key) DO UPDATE SET owner_id = EXCLUDED.owner_id, "
                "connector_account_id = EXCLUDED.connector_account_id"
            ),
            {
                "key": key,
                "peer": str(identities["recipient_id"]),
                "owner": identities["owner_id"],
                "account": identities["account_id"],
            },
        )
        await session.commit()

    first = await study_followup.send_due(
        db_session_factory, now=CAIRO_AFTERNOON, batch=5
    )
    assert first["sent"] == 1

    async with db_session_factory() as session:
        bodies = [
            row["body"]
            for row in (
                await session.execute(
                    text(
                        "SELECT payload->>'text' AS body "
                        "FROM public.kemet_connector_outbox ORDER BY created_at"
                    )
                )
            ).mappings().all()
        ]
    assert len(bodies) == 1
    assert bodies[0].startswith("سألت قبل كده عن الفقه.")
    assert "بلاش متابعة" in bodies[0]

    # Two hours later the window is still open, so only the daily cap and the
    # one-message-per-topic rule can be what keeps it quiet.
    second = await study_followup.send_due(
        db_session_factory, now=CAIRO_AFTERNOON + timedelta(hours=2), batch=5
    )
    assert second["sent"] == 0
