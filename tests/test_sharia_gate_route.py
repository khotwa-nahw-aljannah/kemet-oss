"""البوابة على المسار الحقيقي: سؤال فقه بلا مصدر مايوصلش للموديل أصلًا."""
from __future__ import annotations

import json
import uuid
from types import SimpleNamespace

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app import api, model_registry
from app.brain import sharia_gate
from app.db import get_session
from app.security import get_current_user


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


def test_fiqh_question_without_a_source_never_reaches_the_model(client, monkeypatch):
    """الموديل مابيتندهش خالص — البوابة بتمنع الرد من معرفته."""
    called = {"n": 0}

    def boom(*_args, **_kwargs):
        called["n"] += 1
        raise AssertionError("model must not be called for an unsourced sharia question")

    monkeypatch.setattr(model_registry, "build", boom)
    response = client.post("/api/chat/stream",
                           json={"message": "أنواع العصبات النسبية"})
    frames = _frames(response.text)
    reply = "".join(str(f.get("delta") or "") for f in frames)
    assert sharia_gate.UNSOURCED_REPLY in reply
    assert any(f.get("status") == "sharia_no_source" for f in frames)
    assert called["n"] == 0


def test_an_empty_reply_is_never_sent_to_the_student(client, monkeypatch):
    """الموديل بيرجع فاضي أحيانًا — الطالب لازم يشوف كلام مفهوم، مش فراغ.

    اتشافت مرتين من ٨ أدوار على كلاودفلير في ١٦ ديسمبر ٢٠٢٦.
    """
    from app import model_registry as registry_module

    class EmptyProvider:
        model = "empty"

        async def stream(self, *_args, **_kwargs):
            if False:  # pragma: no cover — مولد فاضي
                yield ""

    monkeypatch.setattr(registry_module, "build", lambda entry: EmptyProvider())
    response = client.post("/api/chat/stream", json={
        "message": "في مفكوك (س + ص)١٢، النسبة بين معامل الحد الخامس ومعامل الحد الرابع تساوي:"})
    frames = _frames(response.text)
    reply = "".join(str(f.get("delta") or "") for f in frames)
    assert reply.strip() != ""
    # الرد ممكن ييجي من بوابة المادة قبل الموديل (مفيش مقطع للموضوع)، أو من
    # مسار الرد الفاضي. المهم إن الطالب ميشوفش فراغ ولا رسالة تقنية.
    assert "مش لاقي" in reply or "مفيش" in reply or "مش قادر" in reply or "مش متأكد" in reply
    assert reply.strip()
