"""فك الاشتباك: مثال مضاد واحد ونقطة خلاف واحدة، مش جدال أطول."""

import pytest

from app.brain import dispute


def test_a_direct_contradiction_is_a_dispute():
    assert dispute.is_dispute("إنت غلط، الإجابة ٥ مش ٤") is True


def test_insisting_on_own_answer_is_a_dispute():
    assert dispute.is_dispute("أنا متأكد إن الناتج ٤") is True


def test_a_normal_question_is_not_a_dispute():
    assert dispute.hint_for("اشرحلي الفرق بين الرابطة الأيونية والتساهمية") == ""


def test_asking_what_to_do_if_wrong_is_not_a_dispute():
    # «مش صح» في سؤال عادي مش اعتراض على كيميت.
    assert dispute.hint_for("لو حلي مش صح أعمل إيه؟") == ""


def test_empty_text_has_no_hint():
    assert dispute.hint_for("") == ""
    assert dispute.hint_for(None) == ""


def test_the_hint_asks_for_one_counterexample_and_one_disputed_point():
    hint = dispute.hint_for("كلامك غلط")

    assert "مثال مضاد" in hint
    assert "نقطة الخلاف" in hint
    assert "ممنوع الجدال" in hint


def test_signals_do_not_repeat():
    found = dispute.signals("إنت غلط إنت غلط")

    assert found == ["إنت غلط"]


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

    provider = _Recording("جملة قصيرة.")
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


def test_the_dispute_hint_reaches_the_model(client):
    client.post("/api/chat/stream", json={"message": "إنت غلط، الإجابة ٥ مش ٤"})

    systems = [item["text"] for item in client.provider.seen[0] if item.get("role") == "system"]
    assert any("نقطة الخلاف" in text for text in systems)


def test_a_normal_question_gets_no_dispute_hint(client):
    client.post("/api/chat/stream", json={"message": "اشرحلي الرابطة التساهمية"})

    systems = [item["text"] for item in client.provider.seen[0] if item.get("role") == "system"]
    assert not any("نقطة الخلاف" in text for text in systems)
