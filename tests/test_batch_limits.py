"""سقف المستخدم اليومي، وتوقيع البرومبت في /health."""

import pytest
from sqlalchemy import text

from app import prompt_signature, user_limits

TABLE_SQL = """
CREATE TABLE IF NOT EXISTS public.kemet_user_usage (
    owner_id   UUID NOT NULL,
    day        DATE NOT NULL DEFAULT CURRENT_DATE,
    used       INTEGER NOT NULL DEFAULT 0,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (owner_id, day)
)
"""


async def _table(db_session_factory):
    """الجدول موجود من الميجريشن، وفيه مفتاح أجنبي للمستخدمين — فبنعمل مستخدم حقيقي."""
    async with db_session_factory() as session:
        await session.execute(text(TABLE_SQL))
        row = await session.execute(text(
            "INSERT INTO public.kemet_users (email, password_hash) "
            "VALUES (:email, :hash) RETURNING id"
        ), {"email": f"limits-{__import__('uuid').uuid4()}@example.com",
            "hash": "a" * 64})
        owner = row.scalar_one()
        await session.commit()
    return owner


def test_the_cap_comes_from_the_environment(monkeypatch):
    monkeypatch.setenv("KEMET_USER_DAILY_MESSAGES", "7")

    assert user_limits.cap_from_env() == 7


def test_a_broken_cap_falls_back(monkeypatch):
    monkeypatch.setenv("KEMET_USER_DAILY_MESSAGES", "مش رقم")

    assert user_limits.cap_from_env() == user_limits.DEFAULT_CAP


@pytest.mark.asyncio
async def test_the_user_counter_stops_at_the_cap(db_session_factory):
    owner = await _table(db_session_factory)

    async with db_session_factory() as session:
        first = await user_limits.consume(session, owner, cap=2)
        second = await user_limits.consume(session, owner, cap=2)
        third = await user_limits.consume(session, owner, cap=2)

    assert first == (True, 1)
    assert second == (True, 2)
    assert third == (False, 2)


@pytest.mark.asyncio
async def test_used_today_is_per_user(db_session_factory):
    one = await _table(db_session_factory)
    two = await _table(db_session_factory)

    async with db_session_factory() as session:
        await user_limits.consume(session, one, cap=5)
        await user_limits.consume(session, one, cap=5)
        assert await user_limits.used_today(session, one) == 2
        assert await user_limits.used_today(session, two) == 0


def test_the_prompt_signature_is_stable_and_has_every_section():
    payload = prompt_signature.payload()

    assert len(payload["version"]) == 12
    assert set(payload["sections"]) == {
        "identity", "persona", "owner", "voice", "thinking", "teaching", "limits", "reply"}


def test_changing_one_section_changes_only_that_section():
    from app.brain import policy_sections, prompts

    edited = policy_sections.replace("limits", "متقولش أبدًا إنك ذكاء صناعي.\n",
                                     prompts.SYSTEM_PROMPT)
    before = prompt_signature.payload()
    after = prompt_signature.payload(edited)

    assert before["version"] != after["version"]
    assert before["sections"]["limits"] != after["sections"]["limits"]
    assert before["sections"]["voice"] == after["sections"]["voice"]


def test_health_carries_the_prompt_signature():
    from fastapi.testclient import TestClient

    from app.main import app

    body = TestClient(app).get("/health").json()

    assert body["prompt"]["version"] == prompt_signature.version()
    assert body["status"] == "ok"


class _Echo:
    async def stream(self, messages):
        yield "تمام."


def _chat_client(db_session_factory, monkeypatch, owner):
    """عميل شات حقيقي على نفس مسار /chat/stream، بمزوّد وهمي واحد."""
    from types import SimpleNamespace

    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    from app import model_registry, tool_intent
    from app.api import router as api_router
    from app.db import get_session
    from app.security import get_current_user

    async def _no_tool(text):
        return None

    monkeypatch.setattr(tool_intent, "handle", _no_tool)
    monkeypatch.setattr(tool_intent, "detect", lambda text: None)
    monkeypatch.setattr(model_registry, "usable",
                        lambda: [SimpleNamespace(key="fake", model="m")])
    monkeypatch.setattr(model_registry, "build", lambda entry: _Echo())
    monkeypatch.setattr(model_registry, "record", lambda *a, **k: None)

    app = FastAPI()
    app.include_router(api_router)

    async def _session():
        async with db_session_factory() as session:
            yield session

    app.dependency_overrides[get_session] = _session
    app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(
        id=str(owner), user_id=str(owner))
    return TestClient(app, raise_server_exceptions=False)


async def test_a_denied_cap_returns_the_limited_frame(db_session_factory, monkeypatch):
    """لما العدّاد يرفض، المسار بيرجع «limited» مع مخرج /rescue — من غير ما يبني مزوّد."""
    from app import reply_attempts, user_limits as limits

    reply_attempts.reset()
    owner = await _table(db_session_factory)
    client = _chat_client(db_session_factory, monkeypatch, owner)

    async def _denied(session, owner_id, cap=None):
        return False, 300

    monkeypatch.setattr(limits, "consume", _denied)

    body = client.post("/api/chat/stream", json={"message": "سؤال"}).text

    assert '"limited"' in body
    assert "/rescue" in body
    assert "تمام." not in body


async def test_an_allowed_cap_streams_normally(db_session_factory, monkeypatch):
    """ولما العدّاد يسمح، الرد بيمشي عادي — مفيش تاج ولا كلام عن السقف."""
    from app import reply_attempts, user_limits as limits

    reply_attempts.reset()
    owner = await _table(db_session_factory)
    client = _chat_client(db_session_factory, monkeypatch, owner)

    async def _allowed(session, owner_id, cap=None):
        return True, 1

    monkeypatch.setattr(limits, "consume", _allowed)

    body = client.post("/api/chat/stream", json={"message": "سؤال"}).text

    assert "تمام." in body
    assert "limited" not in body
    assert "حدّك اليومي" not in body
