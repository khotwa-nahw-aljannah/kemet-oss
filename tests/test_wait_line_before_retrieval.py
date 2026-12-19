"""سطر الانتظار بيطلع عند ١٫٥ ثانية، قبل الاسترجاع، ومرة واحدة بس.

١٧ ديسمبر ٢٠٢٦ — قرار الوالد: الطالب اللي بيعدي عشر ثواني في سكوت قرّر إن
التطبيق بايظ قبل ما الإجابة توصل، والإجابة الحلوة مش بتصلّح القرار ده. السطر
كان بيطلع جوه حلقة المزوّد، فكان بيوصل بعد ما الاسترجاع ياخد وقته (٩–٢٠ث في
الدفعة).
"""
from __future__ import annotations

import asyncio
import json
import time
import uuid
from types import SimpleNamespace

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app import api
from app.brain import provider_quota, rag_chat, turn_limits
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


def test_a_slow_retrieval_says_waiting_once_and_early(client, monkeypatch):
    """استرجاع بطيء: سطر واحد بس، وقبل أي كلام من الإجابة، وحالته queued.

    القياس الحي للتوقيت (إن السطر بيوصل عند ~١٫٥ث مش عند ١٤ث) جاي من دُفعة
    حقيقية على الداتابيز، لأن TestClient بيجمّع الجسم كله وبيرجّعه مرة واحدة
    فمفيش ساعة تتقاس هنا.
    """
    state = {"done": False}

    async def _slow_retrieve(_session, _question, k=3, timing=None):
        await asyncio.sleep(3.0)
        state["done"] = True
        return []

    monkeypatch.setattr(rag_chat, "retrieve", _slow_retrieve)
    monkeypatch.setattr(turn_limits, "WAIT_LINE_SECONDS", 0.2)

    frames = _stream(client)
    # 18 Dec 2026 - the line is a notice frame now, not a delta: it used to be
    # streamed as answer text, so 17 of 20 replies carried it inside the answer.
    waits = [f for f in frames
             if provider_quota.WAIT_LINE in str(f.get("notice") or "")]
    assert not [f for f in frames
                if provider_quota.WAIT_LINE in str(f.get("delta") or "")], \
        "the wait line must never be answer text"

    assert len(waits) == 1, f"السطر لازم يطلع مرة واحدة، طلع {len(waits)}"
    assert frames.index(waits[0]) <= 2, "السطر لازم يطلع قبل أي كلام تاني"
    assert any(f.get("status") == "queued" for f in frames)


def test_a_fast_retrieval_says_nothing_about_waiting(client, monkeypatch):
    """استرجاع سريع: أول فريم مش سطر انتظار — مابنستبقش الحدث."""
    async def _fast_retrieve(_session, _question, k=3, timing=None):
        return []

    monkeypatch.setattr(rag_chat, "retrieve", _fast_retrieve)
    monkeypatch.setattr(turn_limits, "WAIT_LINE_SECONDS", 5.0)

    frames = _stream(client)

    assert frames, "لازم يطلع فريم واحد على الأقل"
    assert provider_quota.WAIT_LINE not in str(frames[0].get("delta") or "")
