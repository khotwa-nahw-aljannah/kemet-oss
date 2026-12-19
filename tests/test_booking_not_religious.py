"""نفس الحالة على المسار الحقيقي: سؤال حجز مايوصلش لرفض شرعي.

١٧ ديسمبر ٢٠٢٦ — النص اللي وصل للطالب فعلًا على 2aa6478:
«السؤال ده في مادة شرعية، ومعنديش عليه نص موثّق أجاوب منه دلوقتي. مش هخمّن
في الدين.» على سؤال تذكرة قطار.
"""
from __future__ import annotations

import json
import uuid
from types import SimpleNamespace

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app import api, model_registry
from app.brain import rag_chat, sharia_gate
from app.db import get_session
from app.security import get_current_user

QUESTION = "إزاي أحجز تذكرة قطار من دمياط للقاهرة؟"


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


def _statuses(text: str) -> list[str]:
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
        if isinstance(frame, dict) and frame.get("status"):
            out.append(str(frame["status"]))
    return out


def _reply(text: str) -> str:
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
            out.append(str(frame.get("delta") or ""))
    return "".join(out)


def test_a_train_ticket_is_not_answered_as_a_religious_question(client, monkeypatch):
    async def _retrieve(_session, _question, k=3):
        return []

    monkeypatch.setattr(rag_chat, "retrieve", _retrieve)

    class Provider:
        model = "fake"

        async def stream(self, *_args, **_kwargs):
            yield "تفتح تطبيق سكك حديد مصر، تختار دمياط → القاهرة، وتدفع بالفيزا."

    monkeypatch.setattr(model_registry, "build", lambda entry: Provider())

    response = client.post("/api/chat/stream", json={"message": QUESTION})
    reply = _reply(response.text)
    statuses = _statuses(response.text)
    # الحالة اللي كانت بتحصل: الرد بيتحوّل لسؤال شرعي.
    assert sharia_gate.UNSOURCED_REPLY not in reply, reply
    assert "sharia_no_source" not in statuses, statuses
    assert "سؤال شرعي" not in reply, reply
