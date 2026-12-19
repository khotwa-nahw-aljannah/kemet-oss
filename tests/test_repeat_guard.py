"""«آخر كلمة»: التكرار بعد الشرح بياخد جملة قصيرة وخطوة، مش شرح جديد."""

import pytest

from app.brain import repeat_guard


def test_the_same_text_twice_is_a_repeat():
    assert repeat_guard.is_repeat("مش فاهم يعني إيه رابط تساهمي",
                                  ["مش فاهم يعني إيه رابط تساهمي"]) is True


def test_a_near_identical_text_is_a_repeat():
    assert repeat_guard.is_repeat("مش فاهم يعني ايه الرابطة التساهمية",
                                  ["مش فاهم يعني إيه رابط تساهمي"]) is True


def test_a_new_question_is_not_a_repeat():
    assert repeat_guard.is_repeat("طيب يعني الرابطة الأيونية إيه",
                                  ["مش فاهم يعني إيه رابط تساهمي"]) is False


def test_no_history_means_no_hint():
    assert repeat_guard.hint_for("مش فاهم", []) == ""


def test_the_hint_forbids_a_new_explanation():
    hint = repeat_guard.hint_for("مش فاهم", ["مش فاهم"])

    assert "متعيدش الشرح" in hint
    assert "خطوة عملية" in hint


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


def test_the_repeat_hint_reaches_the_model(client):
    client.post("/api/chat/stream", json={
        "message": "مش فاهم يعني إيه رابط تساهمي",
        "history": ["مش فاهم يعني إيه رابط تساهمي"],
    })

    systems = [item["text"] for item in client.provider.seen[0] if item.get("role") == "system"]
    assert any("متعيدش الشرح" in text for text in systems)


def test_a_first_time_question_gets_no_repeat_hint(client):
    client.post("/api/chat/stream", json={
        "message": "مش فاهم يعني إيه رابط تساهمي",
        "history": ["اشرح لي الرابطة الأيونية"],
    })

    systems = [item["text"] for item in client.provider.seen[0] if item.get("role") == "system"]
    assert not any("متعيدش الشرح" in text for text in systems)
