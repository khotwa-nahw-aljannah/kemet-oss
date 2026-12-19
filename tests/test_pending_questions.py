"""سجل الأسئلة المعلّقة: قرار الشك + الصف الحقيقي + نسبة المعلّق + المسار."""
import asyncio
import uuid

import pytest
from sqlalchemy import text

from app.brain import pending_questions as pq


def test_a_curricular_question_with_no_curriculum_text_is_parked():
    out = pq.signals(question="الفرق بين التشبيه والاستعارة", curriculum_hits=0)

    assert out["park"] is True
    assert pq.NO_CURRICULUM_TEXT in out["reasons"]


def test_casual_chat_is_not_parked():
    out = pq.signals(question="صباح الخير يا كيميت", curriculum_hits=0)

    assert out["park"] is False and out["reasons"] == []


def test_two_rounds_of_confusion_park_the_question():
    out = pq.signals(question="مش فاهم", history=["مش فاهم", "مش فاهم"], curriculum_hits=5)

    assert out["park"] is True
    assert pq.REPEATED_CONFUSION in out["reasons"]


def test_an_unsourced_number_parks_even_when_text_matched():
    out = pq.signals(question="الفرق بين التشبيه والاستعارة",
                     unsourced_numbers=2, curriculum_hits=3)

    assert out["park"] is True
    assert out["reasons"] == [pq.UNSOURCED_NUMBER]


def _run(factory, body):
    async def main():
        async with factory() as session:
            return await body(session)
    return asyncio.run(main())


def test_record_writes_every_field_to_a_real_row(db_session_factory):
    owner = uuid.uuid4()

    async def body(session):
        saved = await pq.record(
            session, owner, "الفرق بين التشبيه والاستعارة",
            subject="البلاغة", grade="الثاني الثانوي", attempts="curriculum_hits=0",
            model="pollinations:openai-fast", reason=pq.NO_CURRICULUM_TEXT)
        rows = await pq.open_rows(session, owner)
        return saved, rows

    saved, rows = _run(db_session_factory, body)
    assert saved["id"] and rows
    row = rows[0]
    assert row["question"] == "الفرق بين التشبيه والاستعارة"
    assert row["subject"] == "البلاغة"
    assert row["grade"] == "الثاني الثانوي"
    assert row["model"] == "pollinations:openai-fast"
    assert row["reason"] == pq.NO_CURRICULUM_TEXT
    assert row["status"] == "open"


def test_rate_is_parked_per_hundred_answered(db_session_factory):
    owner = uuid.uuid4()
    person = uuid.uuid4()

    async def body(session):
        await session.execute(text("INSERT INTO public.kemet_users (id) VALUES (:o) "
                                   "ON CONFLICT DO NOTHING"), {"o": owner})
        for index in range(4):
            await session.execute(text(
                "INSERT INTO public.kemet_turns "
                "(owner_id, person_id, text, text_key, first_provider, dedupe_bucket, status) "
                "VALUES (:o, :p, :t, :k, 'fake', now(), 'answered')"),
                {"o": owner, "p": person, "t": f"س{index}", "k": f"k{index}"})
        await session.commit()
        await pq.record(session, owner, "سؤال معلّق", reason=pq.GUARD_DOUBT)
        return await pq.rate(session, owner)

    out = _run(db_session_factory, body)
    assert out["answered"] >= 4
    assert out["parked"] >= 1
    assert out["per_hundred"] is not None


@pytest.fixture
def chat_client(db_session_factory, monkeypatch):
    from types import SimpleNamespace

    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    from app import model_registry, tool_intent
    from app.api import router as api_router
    from app.db import get_session
    from app.security import get_current_user

    class _Echo:
        def __init__(self, reply):
            self.reply = reply

        async def stream(self, messages):
            yield self.reply

    provider = _Echo("الاستعارة تشبيه حُذف أحد طرفيه.")
    monkeypatch.setattr(tool_intent, "handle", lambda text: asyncio.sleep(0, result=None))
    monkeypatch.setattr(tool_intent, "detect", lambda text: None)
    monkeypatch.setattr(model_registry, "usable", lambda: [SimpleNamespace(key="fake")])
    monkeypatch.setattr(model_registry, "build", lambda entry: provider)
    monkeypatch.setattr(model_registry, "record", lambda *a, **k: None)

    app = FastAPI()
    app.include_router(api_router)
    owner = uuid.uuid4()

    async def _session():
        async with db_session_factory() as session:
            yield session

    app.dependency_overrides[get_session] = _session
    app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(
        id=str(owner), user_id=str(owner))
    return TestClient(app, raise_server_exceptions=False), owner


def test_the_chat_path_parks_a_doubtful_answer_and_says_one_line(chat_client, db_session_factory):
    client, owner = chat_client
    response = client.post("/api/chat/stream", json={"message": "الفرق بين التشبيه والاستعارة"})

    assert response.status_code == 200
    assert pq.LINE in response.text

    async def body(session):
        return await pq.open_rows(session, owner)

    rows = _run(db_session_factory, body)
    assert rows and rows[0]["question"] == "الفرق بين التشبيه والاستعارة"
    assert pq.NO_CURRICULUM_TEXT in rows[0]["reason"]
