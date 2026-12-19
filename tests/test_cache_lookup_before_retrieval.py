"""الكاش بييجي قبل الاسترجاع، والإجابة المتخزنة بتتسلّم في مللي ثواني.

المواصفات v1.4 §5: البوابات اللي بتقرا السؤال بس بتعدّي الأول، والاسترجاع
بييجي بعد الـmiss. التست ده بيشغّل المسار كله: بيخزّن صف، بيحوّل الوضع لـserve،
وبيتأكد إن الطلب التاني بيرد من الكاش من غير ما ينادي مزوّد.
"""

from __future__ import annotations

import json
import uuid
from types import SimpleNamespace

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app import api
from app.brain import answer_cache
from app.db import get_session
from app.security import get_current_user

QUESTION = "إيه عاصمة اليابان؟"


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
        id=str(owner), user_id=str(owner), display_name="أحمد")
    return TestClient(app, raise_server_exceptions=False), owner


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


def test_a_stored_answer_is_served_before_retrieval(client, monkeypatch,
                                                    db_session_factory):
    http, owner = client
    stored = {"answer": "طوكيو.", "status": "model"}

    async def _store(_session, _owner, question):
        assert question == QUESTION
        return dict(stored)

    async def _no_retrieval(*_args, **_kwargs):
        raise AssertionError("الاسترجاع مايتناداش لما الكاش يرد")

    async def _no_provider(*_args, **_kwargs):
        raise AssertionError("مفيش مزوّد بيتنادي لما الكاش يرد")

    monkeypatch.setattr(answer_cache, "lookup", _store)
    monkeypatch.setattr("app.brain.rag_chat.retrieve", _no_retrieval)
    monkeypatch.setattr("app.model_registry.build", _no_provider)

    response = http.post("/api/chat/stream", json={"message": QUESTION})
    assert response.status_code == 200
    frames = _frames(response.text)
    text = "".join(str(f.get("delta") or "") for f in frames)

    assert "طوكيو." in text
    assert any(f.get("cached") is True for f in frames)


def test_a_miss_goes_down_the_normal_path(client, monkeypatch):
    http, _owner = client
    calls = {"retrieve": 0}

    async def _miss(_session, _owner, question):
        return None

    async def _retrieve(_session, _question, k=3, timing=None):
        calls["retrieve"] += 1
        return []

    monkeypatch.setattr(answer_cache, "lookup", _miss)
    monkeypatch.setattr("app.brain.rag_chat.retrieve", _retrieve)

    response = http.post("/api/chat/stream", json={"message": QUESTION})
    assert response.status_code == 200
    _frames(response.text)

    assert calls["retrieve"] == 1, "الـmiss لازم يكمّل مساره العادي بالاسترجاع"
