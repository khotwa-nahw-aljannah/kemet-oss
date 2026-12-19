"""معلومة عامة صح ماتترفضش عشان مفيش مصدر — تتقال بوسمها.

١٧ ديسمبر ٢٠٢٦ — «إيه عاصمة أستراليا؟» على الخدمة الحية: الموديل رد
«عاصمة أستراليا هي مدينة كانبيرا…»، والبوابة ردّت «مش قادر أتأكد».
"""
from __future__ import annotations

import json
import uuid
from types import SimpleNamespace

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app import api, model_registry
from app.brain import general_grounding, rag_chat
from app.db import get_session
from app.security import get_current_user

QUESTION = "إيه عاصمة أستراليا؟"
ANSWER = "عاصمة أستراليا هي مدينة كانبيرا."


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


def test_a_known_fact_is_answered_with_its_label_not_refused(client, monkeypatch):
    async def _retrieve(_session, _question, k=3, **_kwargs):
        return []

    async def _lookup(_question):
        return ""

    monkeypatch.setattr(rag_chat, "retrieve", _retrieve)
    monkeypatch.setattr(general_grounding, "lookup", _lookup)
    monkeypatch.setattr(general_grounding, "looks_factual", lambda _q: True)

    class Provider:
        model = "fake"

        async def stream(self, *_args, **_kwargs):
            yield ANSWER

    monkeypatch.setattr(model_registry, "build", lambda *a, **k: Provider())

    response = client.post("/api/chat/stream", json={"message": QUESTION})
    frames = _frames(response.text)
    reply = "".join(str(f.get("delta") or "") for f in frames)
    statuses = [str(f.get("status")) for f in frames if f.get("status")]

    assert general_grounding.NOT_CONFIRMED not in reply, reply
    assert "كانبيرا" in reply, (reply, frames)
    # الوسم اتشال بقرار صاحب الحساب ١٩ ديسمبر: الإجابة نفسها هي اللي بتوصل.
    assert "من معرفتي العامة" not in reply, reply
    # الحقيقة الثابتة بقت من الجدول الحتمي، مش من الموديل بوسم.
    assert "stable_fact" in statuses, statuses


def test_a_book_answer_never_wears_the_general_knowledge_label(client, monkeypatch):
    """الوسم مايتلزقش على إجابة من كتاب: ده أسوأ من الرفض اللي اتحل مكانه."""
    question = "إيه حكم صلاة الجمعة على المسافر؟"

    async def _retrieve(_session, _question, k=3, **_kwargs):
        return [{"text": "صلاة الجمعة واجبة على كل مسلم مقيم.", "body": "صلاة الجمعة واجبة على كل مسلم مقيم.",
                 "page": 12, "book": "الفقه", "doc_id": "curriculum:fiqh",
                 "unit": "الجمعة", "rank": 0.9, "score": 0.9, "title": "الجمعة"}]

    async def _lookup(_question):
        return ""

    monkeypatch.setattr(rag_chat, "retrieve", _retrieve)
    monkeypatch.setattr(general_grounding, "lookup", _lookup)
    monkeypatch.setattr(general_grounding, "looks_factual", lambda _q: True)

    class Provider:
        model = "fake"

        async def stream(self, *_args, **_kwargs):
            yield "صلاة الجمعة واجبة على المقيم، وتسقط عن المسافر."

    monkeypatch.setattr(model_registry, "build", lambda *a, **k: Provider())

    response = client.post("/api/chat/stream", json={"message": question})
    frames = _frames(response.text)
    reply = "".join(str(f.get("delta") or "") for f in frames)
    statuses = [str(f.get("status")) for f in frames if f.get("status")]
    assert "من معرفتي العامة" not in reply, reply
    assert "general_knowledge" not in statuses, statuses
