"""حالة المنهج: الشجرة من جدول المنهج، وآخر لمسة من سجل الأسئلة."""

import asyncio
import os
import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.brain import curriculum_state


def _run(coro):
    return asyncio.run(coro)


async def _with_session(callback):
    engine = create_async_engine(os.environ["KEMET_TEST_DATABASE_URL"])
    factory = async_sessionmaker(engine, expire_on_commit=False)
    async with factory() as session:
        owner = uuid.uuid4()
        await session.execute(text("DELETE FROM public.kemet_curriculum"))
        await session.execute(text(
            "INSERT INTO public.kemet_curriculum "
            "(subject_id, subject_name, branch_id, branch_name, track, bank_key, "
            " bank_name, questions, keywords) VALUES "
            "('fiqh', 'الفقه', 'taharat', 'الطهارة', '', 'bk-1', 'بنك الطهارة', 10, '{}'), "
            "('fiqh', 'الفقه', 'salah', 'الصلاة', '', 'bk-2', 'بنك الصلاة', 8, '{}')"))
        await session.commit()
        try:
            return await callback(session, owner)
        finally:
            await session.execute(text("DELETE FROM public.kemet_curriculum_log "
                                       "WHERE owner_id = :o"), {"o": owner})
            await session.execute(text("DELETE FROM public.kemet_curriculum"))
            await session.commit()
            await engine.dispose()


def test_the_tree_comes_from_the_curriculum_table():
    async def check(session, owner):
        return await curriculum_state.nodes(session)

    nodes = _run(_with_session(check))
    ids = {node["id"] for node in nodes}
    assert "subject:fiqh" in ids
    assert "branch:fiqh:taharat" in ids
    assert "bank:bk-1" in ids
    parent = next(n for n in nodes if n["id"] == "bank:bk-1")["parent_id"]
    assert parent == "branch:fiqh:taharat"


def test_stale_lessons_uses_the_real_last_touch():
    async def check(session, owner):
        old = datetime.now(timezone.utc) - timedelta(days=40)
        recent = datetime.now(timezone.utc) - timedelta(days=2)
        await session.execute(text(
            "INSERT INTO public.kemet_curriculum_log (owner_id, question, verdict, chapter, created_at) "
            "VALUES (:o, 'س', 'ok', 'الطهارة', :t)"), {"o": owner, "t": old})
        await session.execute(text(
            "INSERT INTO public.kemet_curriculum_log (owner_id, question, verdict, chapter, created_at) "
            "VALUES (:o, 'س', 'ok', 'الصلاة', :t)"), {"o": owner, "t": recent})
        await session.commit()
        return await curriculum_state.stale(session, owner)

    result = _run(_with_session(check))
    assert result["checked"] == 2
    titles = [row["lesson"] for row in result["stale"]]
    assert "الطهارة" in titles
    assert "الصلاة" not in titles


def test_headings_without_training_marks_the_untouched_branch():
    async def check(session, owner):
        await session.execute(text(
            "INSERT INTO public.kemet_curriculum_log (owner_id, question, verdict, chapter) "
            "VALUES (:o, 'س', 'ok', 'الطهارة')"), {"o": owner})
        await session.commit()
        return await curriculum_state.uncovered(session, owner)

    result = _run(_with_session(check))
    bare_titles = [row["title"] for row in result["bare"]]
    assert "الصلاة" in bare_titles or "بنك الصلاة" in bare_titles
    assert "الطهارة" not in bare_titles


def test_both_functions_are_actually_called(monkeypatch):
    from kemet_ext import curriculum_coverage, exam_session

    seen = []
    original_stale = exam_session.stale_lessons
    original_bare = curriculum_coverage.headings_without_training

    def spy_stale(lessons, today, safe_days=21):
        seen.append("stale")
        return original_stale(lessons, today, safe_days)

    def spy_bare(nodes, questions):
        seen.append("bare")
        return original_bare(nodes, questions)

    monkeypatch.setattr(exam_session, "stale_lessons", spy_stale)
    monkeypatch.setattr(curriculum_coverage, "headings_without_training", spy_bare)

    async def check(session, owner):
        await curriculum_state.stale(session, owner)
        await curriculum_state.uncovered(session, owner)

    _run(_with_session(check))
    assert seen == ["stale", "bare"]


def test_the_two_routes_answer_with_the_real_state(db_session_factory):
    from types import SimpleNamespace

    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    from app.api import router as api_router
    from app.db import get_session
    from app.security import get_current_user

    owner = uuid.uuid4()

    async def seed():
        async with db_session_factory() as session:
            await session.execute(text("DELETE FROM public.kemet_curriculum"))
            await session.execute(text(
                "INSERT INTO public.kemet_curriculum "
                "(subject_id, subject_name, branch_id, branch_name, track, bank_key, "
                " bank_name, questions, keywords) VALUES "
                "('fiqh', 'الفقه', 'taharat', 'الطهارة', '', 'bk-1', 'بنك الطهارة', 10, '{}')"))
            old = datetime.now(timezone.utc) - timedelta(days=40)
            await session.execute(text(
                "INSERT INTO public.kemet_curriculum_log (owner_id, question, verdict, chapter, created_at) "
                "VALUES (:o, 'س', 'ok', 'الطهارة', :t)"), {"o": owner, "t": old})
            await session.commit()

    async def cleanup():
        async with db_session_factory() as session:
            await session.execute(text("DELETE FROM public.kemet_curriculum_log "
                                       "WHERE owner_id = :o"), {"o": owner})
            await session.execute(text("DELETE FROM public.kemet_curriculum"))
            await session.commit()

    _run(seed())
    app = FastAPI()
    app.include_router(api_router)

    async def _session():
        async with db_session_factory() as session:
            yield session

    app.dependency_overrides[get_session] = _session
    app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(
        id=str(owner), user_id=str(owner))
    client = TestClient(app, raise_server_exceptions=False)

    stale = client.get("/api/curriculum/stale")
    uncovered = client.get("/api/curriculum/uncovered")
    _run(cleanup())

    assert stale.status_code == 200
    assert stale.json()["checked"] == 1
    assert [row["lesson"] for row in stale.json()["stale"]] == ["الطهارة"]
    assert uncovered.status_code == 200
    assert "bare" in uncovered.json()


def test_a_touched_branch_does_not_leave_its_banks_looking_untouched():
    async def check(session, owner):
        await session.execute(text(
            "INSERT INTO public.kemet_curriculum_log (owner_id, question, verdict, chapter) "
            "VALUES (:o, 'س', 'ok', 'الصلاة')"), {"o": owner})
        await session.commit()
        return await curriculum_state.uncovered(session, owner)

    result = _run(_with_session(check))
    titles = [row["title"] for row in result["bare"]]
    assert "بنك الصلاة" not in titles      # فرعه اتلمس
    assert "الصلاة" not in titles
    assert "بنك الطهارة" in titles         # فرع تاني مالمسوش
