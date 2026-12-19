"""السؤال الناقص: بنسأل توضيح واحد بدل ما الموديل يخترع — وكشف بلا شبكة."""
from __future__ import annotations

from types import SimpleNamespace

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app import model_registry
from app.api import router as api_router
from app.db import get_session
from app.question_guard import clarifying_question
from app.security import get_current_user


@pytest.mark.parametrize("prompt,expected", [
    ("اشرحلي", "الموضوع"),
    ("حل", "المسألة"),
    ("حل المسألة", "المسألة"),
    ("أعرب", "إعرابها"),
    ("ترجم", "ترجمته"),
    ("ما معنى", "ناقص"),
    ("ما الفرق بين", "ناقص"),
])
def test_incomplete_questions_get_one_clarifying_line(prompt, expected):
    question = clarifying_question(prompt)

    assert question is not None
    assert expected in question


@pytest.mark.parametrize("prompt", [
    "اشرحلي الرابطة التساهمية",
    "حل 3x = 21",
    "أعرب: كاد الطالب ينجح",
    "ما الفرق بين الحمض والقاعدة",
    "ما معنى الكناية",
    "عايز أعرف إعراب كلمة الطالب",
    "",
])
def test_complete_questions_pass_through(prompt):
    assert clarifying_question(prompt) is None


def test_the_chat_stream_asks_instead_of_calling_the_model(monkeypatch):
    """سؤال ناقص = توضيح فوري، ومفيش أي نداء مزوّد (يعني مفيش اختراع)."""
    called = {"n": 0}

    class Provider:
        async def stream(self, turns):
            called["n"] += 1
            yield "جواب"

    entry = SimpleNamespace(key="fake")
    monkeypatch.setattr(model_registry, "usable", lambda: [entry])
    monkeypatch.setattr(model_registry, "build", lambda e: Provider())
    monkeypatch.setattr(model_registry, "record", lambda *a, **k: None)

    app = FastAPI()
    app.include_router(api_router)

    async def _session():
        yield None

    app.dependency_overrides[get_session] = _session
    app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(
        id="00000000-0000-0000-0000-000000000000",
        user_id="00000000-0000-0000-0000-000000000000")
    client = TestClient(app, raise_server_exceptions=False)

    with client.stream("POST", "/api/chat/stream", json={"message": "اشرحلي"}) as response:
        body = "".join(response.iter_text())

    assert "تحب أشرح إيه" in body
    assert "needs_clarification" in body and "\"done\": true" in body
    assert called["n"] == 0          # الموديل ماتندهش خالص
