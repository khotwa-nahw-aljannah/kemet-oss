"""سقف الدور كله: ٢٠ ثانية، وبعدها سطر الطالب يعرف يعمل بيه حاجة.

١٧ ديسمبر ٢٠٢٦ — قرار الوالد: إجابة بتوصل بعد ما الطالب يمشي مش إجابة،
وسطر «المزوّدين ماردّوش» بيحكي عن حاجة مالهاش لازمة عنده.
"""
from __future__ import annotations

import json
import uuid
from types import SimpleNamespace

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app import api
from app.brain import rag_chat, turn_limits
from app.db import get_session
from app.security import get_current_user

QUESTION = "إزاي أتعلم سواقة؟"


@pytest.fixture()
def client(db_session_factory):
    app = FastAPI()
    app.include_router(api.router)
    owner = uuid.uuid4()

    async def _session():
        async with db_session_factory() as session:
            yield session

    app.dependency_overrides[get_session] = _session
    app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(
        id=str(owner), user_id=str(owner))
    return TestClient(app, raise_server_exceptions=False)


def _frames(text: str) -> list[dict]:
    out = []
    for raw in text.splitlines():
        line = raw.strip()
        if not line.startswith("data:"):
            continue
        payload = line[5:].strip()
        if not payload or payload == "[DONE]":
            continue
        try:
            frame = json.loads(payload)
        except json.JSONDecodeError:
            continue
        if isinstance(frame, dict):
            out.append(frame)
    return out


def _stream(client) -> list[dict]:
    response = client.post("/api/chat/stream", json={"message": QUESTION})
    assert response.status_code == 200
    return _frames(response.text)


def test_a_turn_past_the_cap_says_try_again_not_the_provider_line(
        client, monkeypatch):
    """السقف عدّى قبل السلسلة: الطالب يسمع السطر اللي بيعمل بيه حاجة."""
    async def _retrieve(_session, _question, k=3, timing=None):
        return []

    monkeypatch.setattr(rag_chat, "retrieve", _retrieve)
    # سقف صفر: الدور عدّاه من أول لحظة، فالمسار بيتقفل قبل أي مزوّد.
    monkeypatch.setattr(turn_limits, "OUTER_TURN_SECONDS", 0.0)

    frames = _stream(client)
    text = "".join(str(f.get("delta") or "") for f in frames)

    assert turn_limits.TOO_LONG_LINE in text
    assert turn_limits.PROVIDER_DOWN_LINE not in text
    assert any(f.get("status") == turn_limits.TOO_LONG_STATUS for f in frames)


def test_a_normal_turn_does_not_say_the_question_took_too_long(
        client, monkeypatch):
    """الاتجاه التاني: سقف ٢٠ ثانية مش بيقطع دور عادي."""
    async def _retrieve(_session, _question, k=3, timing=None):
        return []

    monkeypatch.setattr(rag_chat, "retrieve", _retrieve)
    monkeypatch.setattr(turn_limits, "OUTER_TURN_SECONDS", 20.0)

    frames = _stream(client)
    text = "".join(str(f.get("delta") or "") for f in frames)

    assert turn_limits.TOO_LONG_LINE not in text
    assert not any(f.get("status") == turn_limits.TOO_LONG_STATUS
                   for f in frames)
