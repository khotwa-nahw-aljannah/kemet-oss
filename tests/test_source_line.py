"""سطر المصدر: كل رد بيقول مين جاوب — بالكلام، من غير لينك.

القاعدة: ممنوع أي لينك في الرد (تيليجرام)، وممنوع إحساس كاذب بمصدر. فالرد اللي
جاي من أداة بيقول اسم الأداة، والرد اللي كتبه الموديل بيقول «من غير مصدر محدد».
"""

import json

import pytest

from app.brain import source_line


def test_a_tool_answer_names_the_tool_in_arabic():
    payload = source_line.payload(source_line.TOOL, "web.wikipedia")

    assert payload["kind"] == "tool"
    assert payload["label"] == "ويكيبيديا العربية"
    assert payload["text"] == "المصدر: ويكيبيديا العربية"


def test_a_model_answer_says_it_has_no_source():
    payload = source_line.payload(source_line.MODEL)

    assert payload["kind"] == "model"
    assert "من غير مصدر محدد" in payload["text"]


def test_the_source_line_never_carries_a_link():
    for tool in list(source_line.TOOL_LABELS) + ["", None]:
        text = source_line.payload(source_line.TOOL, tool)["text"]
        assert "http" not in text and "www." not in text

    assert "http" not in source_line.payload(source_line.MODEL)["text"]


def test_an_unknown_tool_still_returns_a_shape_without_a_label():
    payload = source_line.payload(source_line.TOOL, "something.else")

    assert payload["kind"] == "tool"
    assert payload["label"] == ""
    assert payload["text"] == ""


class _Recording:
    def __init__(self, text):
        self.text = text

    async def stream(self, messages):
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

    monkeypatch.setattr(tool_intent, "handle", _no_tool)
    monkeypatch.setattr(tool_intent, "detect", lambda text: None)
    monkeypatch.setattr(model_registry, "usable", lambda: [SimpleNamespace(key="fake")])
    monkeypatch.setattr(model_registry, "build",
                        lambda entry: _Recording("الرابطة التساهمية مشاركة إلكترونات."))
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
    return TestClient(app, raise_server_exceptions=False)


def _frames(text: str) -> list[dict]:
    return [json.loads(line[6:]) for line in text.splitlines() if line.startswith("data: {")]


def test_a_model_answer_streams_then_carries_the_honest_source(client):
    response = client.post("/api/chat/stream",
                           json={"message": "اشرح الرابطة التساهمية"})

    frames = _frames(response.text)
    kinds = [frame.get("source", {}).get("kind") for frame in frames if frame.get("source")]
    assert kinds == ["model"]
    # الستريم مااتغيّرش: أول إطار نص عادي قبل أي سطر مصدر.
    assert frames[0].get("delta")


def test_a_tool_answer_names_the_tool(client, monkeypatch):
    from app import tool_intent

    monkeypatch.setattr(tool_intent, "detect", lambda text: ("web.wikipedia", {"query": "x"}))

    async def _tool(text):
        return "مصر دولة في شمال أفريقيا."

    monkeypatch.setattr(tool_intent, "handle", _tool)

    response = client.post("/api/chat/stream", json={"message": "مصر فين؟"})

    frames = _frames(response.text)
    sources = [frame["source"] for frame in frames if frame.get("source")]
    assert sources and sources[0]["label"] == "ويكيبيديا العربية"


def test_the_tool_source_is_marked_confirmed_and_the_model_one_unsourced():
    tool = source_line.payload(source_line.TOOL, "web.news")
    model = source_line.payload(source_line.MODEL)

    assert tool["certainty"] == source_line.CONFIRMED
    assert model["certainty"] == source_line.UNSOURCED
    assert "اجتهاد" in model["text"]


def test_the_prompt_asks_for_three_certainty_tones():
    from app.brain import prompts

    content = prompts.build_system_content()

    assert "على حد علمي" in content
    assert "فيها خلاف" in content
