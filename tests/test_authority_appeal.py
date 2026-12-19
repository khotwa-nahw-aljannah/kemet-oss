"""«المدرس قال»: طلب الدليل بدل الجدال، والستريم مايتغيّرش."""

import json

import pytest

from app.brain import authority


def test_an_appeal_to_the_teacher_is_detected():
    assert authority.appeals("المدرس قال إن الإجابة كذا") == ["المدرس قال"]


def test_an_appeal_to_the_book_is_detected():
    assert authority.appeals("الكتاب مكتوب فيه كذا") == ["الكتاب مكتوب"]


def test_a_normal_question_has_no_hint():
    assert authority.hint_for("اشرح لي الرابطة التساهمية") == ""


def test_the_hint_asks_for_the_text_or_a_photo():
    hint = authority.hint_for("المدرس قال إن الإجابة كذا")

    assert "نص الكلام" in hint
    assert "صورة" in hint
    assert "متجادلش" in hint


class _Recording:
    def __init__(self, text):
        self.text = text
        self.seen = []

    async def stream(self, messages):
        self.seen.append(messages)
        for word in self.text.split(" "):
            yield word + " "


@pytest.fixture
def client(db_session_factory, monkeypatch):
    import uuid
    from types import SimpleNamespace

    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    from app import model_registry, tool_intent
    from app.api import router as api_router
    from app.db import get_session
    from app.security import get_current_user

    async def _no_tool(text):
        return None

    provider = _Recording("هات نص اللي قاله أو صورة الصفحة.")
    monkeypatch.setattr(tool_intent, "handle", _no_tool)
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
    client = TestClient(app, raise_server_exceptions=False)
    client.provider = provider
    return client


def test_the_hint_reaches_the_model_and_the_reply_still_streams(client):
    response = client.post("/api/chat/stream",
                           json={"message": "المدرس قال إن الإجابة كذا"})

    frames = [json.loads(line[6:]) for line in response.text.splitlines()
              if line.startswith("data: {")]
    assert frames[0].get("delta"), "الرد لازم يبدأ بالستريم زي الأول"
    systems = [item["text"] for item in client.provider.seen[0] if item.get("role") == "system"]
    assert any("نص الكلام" in text for text in systems)


def test_a_normal_question_gets_no_authority_hint(client):
    client.post("/api/chat/stream", json={"message": "اشرح الرابطة التساهمية"})

    systems = [item["text"] for item in client.provider.seen[0] if item.get("role") == "system"]
    assert not any("نص الكلام" in text for text in systems)
