"""الدرجات: سريع/عادي/عميق، والتصعيد اللي بيطلبه الموديل نفسه.

القاعدة: الدرجة بتغيّر ترتيب المزوّدين بس، وكلهم مجانيين. والتصعيد مابيخلّيش
المستخدم يشوف علامة داخلية: العلامة بتتحجز، والسؤال بيتعاد على deep، واللي
بينزل هو رد deep.
"""

import json
import uuid
from types import SimpleNamespace

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app import tiers
from app.api import router as api_router
from app.db import get_session
from app.security import get_current_user


def test_three_tiers_with_arabic_labels():
    keys = [item["key"] for item in tiers.describe()]
    assert keys == ["fast", "standard", "deep"]
    assert all(item["label"] for item in tiers.describe())


def test_an_unknown_tier_falls_back_to_standard():
    assert tiers.normalise("nonsense") == "standard"
    assert tiers.normalise(None) == "standard"
    assert tiers.normalise(" DEEP ") == "deep"


def test_the_deep_chain_prefers_the_stronger_free_providers(monkeypatch):
    from app import model_registry

    entries = [SimpleNamespace(key=key) for key in
               ("pollinations", "gemini", "groq", "cerebras")]
    monkeypatch.setattr(model_registry, "usable", lambda: entries)

    deep = [entry.key for entry in tiers.chain("deep")]
    fast = [entry.key for entry in tiers.chain("fast")]

    # ١٧ ديسمبر ٢٠٢٦: المزوّدين بمفتاح بقوا الأول (gemini ثم groq)، والباقي
    # المتاح بيلحقهم في الآخر — الترتيب ده قرار خصوصية مش ترتيب سرعة.
    assert deep[:2] == ["gemini", "groq"]
    assert fast[0] == "pollinations"     # السريع بلا مفتاح: أول المتاح
    assert set(deep) == {"pollinations", "gemini", "groq", "cerebras"}


def test_a_tier_with_nothing_available_falls_back_to_the_normal_order(monkeypatch):
    from app import model_registry

    entries = [SimpleNamespace(key="pollinations")]
    monkeypatch.setattr(model_registry, "usable", lambda: entries)

    assert [entry.key for entry in tiers.chain("deep")] == ["pollinations"]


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


class _Scripted:
    """مزوّد بيرجّع نص محدد، وبيسجّل اسمه في القايمة عشان نعرف مين اتنادى."""

    def __init__(self, name, text, calls):
        self.name = name
        self.text = text
        self.calls = calls

    async def stream(self, messages):
        self.calls.append(self.name)
        for word in self.text.split(" "):
            yield word + " "


def _wire(monkeypatch, replies):
    from app import model_registry, tool_intent

    async def _no_tool(text):
        return None

    calls = []
    entries = [SimpleNamespace(key=key) for key in replies]
    monkeypatch.setattr(tool_intent, "handle", _no_tool)
    monkeypatch.setattr(model_registry, "usable", lambda: entries)
    monkeypatch.setattr(model_registry, "build",
                        lambda entry: _Scripted(entry.key, replies[entry.key], calls))
    monkeypatch.setattr(model_registry, "record", lambda *a, **k: None)
    return calls


def test_the_request_can_ask_for_a_tier(client, monkeypatch):
    calls = _wire(monkeypatch, {"pollinations": "رد سريع", "gemini": "رد عميق"})

    response = client.post("/api/chat/stream",
                           json={"message": "اشرح الرابطة", "tier": "deep"})

    assert "gemini" in calls
    assert "pollinations" not in calls


def test_the_model_can_escalate_itself_and_the_marker_never_reaches_the_user(client, monkeypatch):
    # ١٧ ديسمبر ٢٠٢٦: أول السلسلة بقى gemini، فالتصعيد بيبدأ منه.
    calls = _wire(monkeypatch, {
        "gemini": tiers.ESCALATION_MARKER,
        "groq": "الحل بالتفصيل خطوة خطوة.",
    })

    response = client.post("/api/chat/stream", json={"message": "احسب تكامل x^2"})

    assert calls[0] == "gemini" and "groq" in calls
    assert tiers.ESCALATION_MARKER not in response.text
    # النص بينزل مقسّم على إطارات، فبنجمعه الأول وبعدين ندور عليه.
    deltas = "".join(json.loads(line[6:]).get("delta", "")
                     for line in response.text.splitlines()
                     if line.startswith("data: {"))
    assert "خطوة خطوة" in deltas
    status = [json.loads(line[6:]) for line in response.text.splitlines()
              if line.startswith("data: {")][-1]
    assert status["tier"] == "deep"
    assert status["escalated"] is True

