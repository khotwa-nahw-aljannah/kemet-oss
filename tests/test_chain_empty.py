"""سلسلة المزوّدين: علامة التصعيد ما توصلش للطالب، والرد الفاضي ينقل للي بعده."""

from __future__ import annotations

import uuid
from types import SimpleNamespace

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app import api, model_registry, tiers
from app.api import _escalation_only
from app.db import get_session
from app.security import get_current_user


def test_bare_escalation_word_counts_as_the_marker():
    assert _escalation_only("تصعيد")
    assert _escalation_only(tiers.ESCALATION_MARKER)
    assert _escalation_only("[[تصعيد]] ")
    assert not _escalation_only("التصعيد في الحج معناه التعجيل")


async def test_empty_provider_moves_to_the_next_one(db_session_factory):
    """مزوّد بيرد فاضي: الطالب ياخد رد اللي بعده، مش رسالة «مش قادر»."""
    class Empty:
        async def stream(self, turns):
            if False:
                yield ""
            return

    class Working:
        async def stream(self, turns):
            for piece in ("الطالبُ ", "فاعل مرفوع."):
                yield piece

    first = next(e for e in model_registry.ENTRIES if e.key == "pollinations")
    second = next(e for e in model_registry.ENTRIES if e.key == "gemini")
    import pytest

    monkeypatch = pytest.MonkeyPatch()
    monkeypatch.setattr(model_registry, "usable", lambda: [first, second])
    monkeypatch.setattr(model_registry, "build",
                        lambda e: Empty() if e.key == "pollinations" else Working())
    monkeypatch.setattr(model_registry, "record", lambda *a, **k: None)

    app = FastAPI()
    app.include_router(api.router)

    async def _session():
        async with db_session_factory() as session:
            yield session

    app.dependency_overrides[get_session] = _session
    owner = uuid.uuid4()
    app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(
        id=str(owner), user_id=str(owner))
    client = TestClient(app, raise_server_exceptions=False)

    try:
        with client.stream("POST", "/api/chat/stream",
                           json={"message": "أعرب كلمة الطالب في: نجح الطالبُ."}) as response:
            body = "".join(response.iter_text())
    finally:
        monkeypatch.undo()

    assert "فاعل مرفوع" in body
    assert "مش قادر أطلع رد" not in body


def test_broken_tool_output_never_reaches_the_student():
    from app.api import _tool_noise

    broken = "الخطوات:\n• Eq(5, 17)\n• solve(False, x)\nالنتيجة: []"
    assert _tool_noise(broken)
    assert not _tool_noise("س = ٦ لأن ٢×٦ + ٥ = ١٧")
