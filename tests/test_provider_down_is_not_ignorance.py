"""«مش عارف» و«الخدمة مشغولة» حالتين مختلفتين، والجملة لازم تفرّق.

١٧ ديسمبر ٢٠٢٦ — «إزاي أتعلم سواقة؟» ردّ «مش عارف أجاوب على السؤال ده دلوقتي»
وجيميني وكيلو شغالين في /health. الجملة كانت بتخفي فشل المزوّدين.
"""
from __future__ import annotations

import json
import uuid
from types import SimpleNamespace

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app import api, model_registry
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


def test_a_dead_provider_chain_says_the_service_is_busy(client, monkeypatch):
    async def _retrieve(_session, _question, k=3):
        return []

    monkeypatch.setattr(rag_chat, "retrieve", _retrieve)

    class DeadProvider:
        model = "dead"

        async def stream(self, *_args, **_kwargs):
            raise RuntimeError("provider down")
            yield ""  # pragma: no cover

    monkeypatch.setattr(model_registry, "build", lambda entry: DeadProvider())

    response = client.post("/api/chat/stream", json={"message": QUESTION})
    frames = _frames(response.text)
    reply = "".join(str(f.get("delta") or "") for f in frames)
    statuses = [str(f.get("status")) for f in frames if f.get("status")]

    # مش جملة «مش عارف»: دي كانت بتخلّي الفشل يبان جهل.
    assert turn_limits.NO_ANSWER_LINE not in reply, reply
    assert "مشغول" in reply or "مزوّد" in reply, reply
    assert "provider_unavailable" in statuses or "quota_exhausted" in statuses, statuses
