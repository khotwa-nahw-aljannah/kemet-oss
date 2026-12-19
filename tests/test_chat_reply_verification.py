"""الستريم بيفضل ستريم، والتصحيح بييجي بعده.

شرط أحمد: الرد ينزل وهو بيتكتب زي شات جي بي تي. فالتحقق مينفعش يستنى الرد
كله قبل أول حرف. القاعدة هنا: التوكنات بتنزل فورًا، وبعد آخر توكن بييجي
إطار تصحيح لو فيه رقم من غير مصدر — والرد المصحح هو اللي يفضل في التاريخ.
"""

import json
import uuid
from types import SimpleNamespace

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api import _chat_reply_correction, router as api_router
from app.db import get_session
from app.security import get_current_user


def test_an_invented_figure_produces_a_correction():
    correction = _chat_reply_correction("الاشتراك بيبدأ من ٤٩٩ جنيه في الشهر.",
                                        "بكام الاشتراك؟")

    assert correction is not None
    assert "٤٩٩" not in correction["text"]
    assert correction["struck"]
    assert correction["note"]


def test_a_figure_the_user_gave_needs_no_correction():
    assert _chat_reply_correction("زي ما قلت، ٢٥٠ جنيه.", "دفعت ٢٥٠ جنيه، ده كويس؟") is None


def test_a_plain_reply_needs_no_correction():
    reply = "الرابطة التساهمية هي مشاركة إلكترونات بين ذرتين."
    assert _chat_reply_correction(reply, "اشرح الرابطة التساهمية") is None


def test_a_reply_that_is_only_a_figure_becomes_an_honest_line():
    correction = _chat_reply_correction("٤٩٩ جنيه.", "بكام؟")

    assert correction is not None
    assert "٤٩٩" not in correction["text"]
    assert correction["text"].strip()


@pytest.fixture
def client(db_session_factory):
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


class _FakeProvider:
    def __init__(self, text):
        self.text = text

    async def stream(self, messages):
        for word in self.text.split(" "):
            yield word + " "


def test_the_reply_streams_first_and_the_correction_comes_after(client, monkeypatch):
    from app import model_registry, tool_intent

    async def _no_tool(text):
        return None

    monkeypatch.setattr(tool_intent, "handle", _no_tool)
    monkeypatch.setattr(model_registry, "usable", lambda: [SimpleNamespace(key="fake")])
    monkeypatch.setattr(model_registry, "build",
                        lambda entry: _FakeProvider("الاشتراك ٤٩٩ جنيه في الشهر."))
    monkeypatch.setattr(model_registry, "record", lambda *a, **k: None)

    response = client.post("/api/chat/stream", json={"message": "بكام الاشتراك؟"})

    frames = [line[6:] for line in response.text.splitlines() if line.startswith("data: {")]
    kinds = []
    correction = None
    for raw in frames:
        payload = json.loads(raw)
        if "delta" in payload:
            kinds.append("delta")
        elif "correction" in payload:
            kinds.append("correction")
            correction = payload["correction"]

    # الرد نزل الأول خالص، والتصحيح جه بعده — مش العكس.
    assert kinds[0] == "delta"
    assert kinds[-1] == "correction"
    assert correction is not None
    assert "٤٩٩" not in correction["text"]
