"""A review the student asks for and then walks away from."""

from __future__ import annotations

import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from sqlalchemy import text

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app import student_memory, study_task  # noqa: E402
from tests.test_brain_drafting import identities  # noqa: F401  (fixture)

NOW = datetime(2026, 12, 12, 15, 0, tzinfo=timezone.utc)


def test_an_explicit_ask_names_its_topic():
    assert study_task.review_request("جهزلي مراجعة على الفقه") == "الفقه"
    assert study_task.review_request("عايز مراجعه في الفيزياء") == "الفيزياء"
    # A question that merely mentions the subject is not a job.
    assert study_task.review_request("إيه حد السرقة في الفقه؟") is None
    assert study_task.review_request("جهزلي مراجعة") is None


def test_cancel_is_its_own_word():
    assert study_task.cancel_request("إلغاء")
    assert study_task.cancel_request("الغاء المراجعة")
    assert not study_task.cancel_request("إيه حد السرقة؟")


async def test_a_job_is_queued_once_and_a_new_one_replaces_it(db_session_factory):
    key = student_memory.student_key("whatsapp", "201000000301")
    async with db_session_factory() as session:
        first = await study_task.start(session, student_key=key, topic="الفقه", now=NOW)
        assert first
        assert (await study_task.running_task(session, key))["id"] == first
        second = await study_task.start(
            session, student_key=key, topic="الفيزياء", now=NOW
        )
        assert second and second != first
        running = await study_task.running_task(session, key)
        assert running["id"] == second
        assert running["topic"] == "الفيزياء"


async def test_three_a_day_is_the_ceiling(db_session_factory):
    key = student_memory.student_key("whatsapp", "201000000302")
    async with db_session_factory() as session:
        for hour in (1, 2, 3):
            started = await study_task.start(
                session,
                student_key=key,
                topic="الفقه",
                now=NOW + timedelta(hours=hour),
            )
            assert started
        assert (
            await study_task.start(
                session, student_key=key, topic="الفقه", now=NOW + timedelta(hours=4)
            )
            is None
        )


async def test_cancelling_leaves_nothing_running(db_session_factory):
    key = student_memory.student_key("whatsapp", "201000000303")
    async with db_session_factory() as session:
        await study_task.start(session, student_key=key, topic="الفقه", now=NOW)
        assert await study_task.cancel(session, key) is True
        assert await study_task.running_task(session, key) is None
        assert await study_task.cancel(session, key) is False


def test_the_questions_come_from_one_subject_and_stop_at_twenty(monkeypatch):
    monkeypatch.setenv("KEMET_BANKS_DIR", "/downloads/banks_all")
    questions = study_task.questions_for("الفقه")
    assert 0 < len(questions) <= study_task.MAX_QUESTIONS
    assert len(set(questions)) == len(questions)


def test_the_message_names_the_topic_and_counts_the_questions():
    body = study_task.render_review("الفقه", ["س١", "س٢"])
    assert body.startswith("مراجعة على الفقه")
    assert "2" in body.splitlines()[0]
    assert "1. س١" in body and "2. س٢" in body


async def test_building_one_review_returns_a_ready_body(monkeypatch):
    monkeypatch.setenv("KEMET_BANKS_DIR", "/downloads/banks_all")
    task = {"topic": "الفقه", "student_key": "k", "id": "1"}
    result = await study_task.build_one(None, task=task)
    assert result["status"] == "ready"
    assert result["count"] <= study_task.MAX_QUESTIONS
    assert result["body"].startswith("مراجعة على الفقه")


async def test_a_topic_with_no_bank_items_is_not_sent_as_an_empty_review(monkeypatch):
    monkeypatch.setenv("KEMET_BANKS_DIR", "/downloads/banks_all")
    task = {"topic": "لا يوجد", "student_key": "k", "id": "2"}
    result = await study_task.build_one(None, task=task)
    assert result["status"] == "empty"
