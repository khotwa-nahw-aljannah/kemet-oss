"""سؤال عن حاجة «قلتلك عليها» والذاكرة فاضية: «معرفش»، مش تخمين.

جاي من تجربة إيرا (عبر i2i، ١٧ ديسمبر ٢٠٢٦): القاعدة نفسها — طابِق الدليل
مع الادعاء. لو السؤال عن كلام سابق ومفيش سجل، الأمانة إنه يقول مالقاش.
"""
from __future__ import annotations

import json
import uuid
from types import SimpleNamespace

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app import api, model_registry
from app.brain import rag_chat
from app.db import get_session
from app.security import get_current_user

QUESTION = "إيه اللي قلتلك عليه امبارح؟"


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


def test_an_empty_memory_is_admitted_not_invented(client, monkeypatch):
    async def _retrieve(_session, _question, k=3):
        return []

    monkeypatch.setattr(rag_chat, "retrieve", _retrieve)

    class Inventing:
        model = "fake"

        async def stream(self, *_args, **_kwargs):
            # الموديل عايز يخترع: «قلتلي إنك بتذاكر رياضة الساعة ٦».
            yield "قلتلي امبارح إنك بتذاكر رياضة الساعة ٦ الصبح وامتحانك يوم ٢٠."

    monkeypatch.setattr(model_registry, "build", lambda entry: Inventing())

    response = client.post("/api/chat/stream", json={"message": QUESTION})
    reply = _reply(response.text)
    assert "بتذاكر رياضة الساعة ٦" not in reply, reply
