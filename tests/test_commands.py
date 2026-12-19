"""الأوامر الصريحة: /deep و/rescue — بأمر المستخدم بس، ومفيش تفعيل أوتوماتيك."""

from app import tiers
from app.brain import commands


def test_deep_is_parsed_and_stripped():
    assert commands.parse("/deep اشرح الرابطة") == ("deep", "اشرح الرابطة")


def test_rescue_is_parsed_case_insensitively():
    assert commands.parse("/RESCUE سعر كام") == ("rescue", "سعر كام")


def test_a_normal_message_has_no_command():
    assert commands.parse("اشرحلي الرابطة التساهمية") == ("", "اشرحلي الرابطة التساهمية")


def test_a_slash_in_the_middle_is_not_a_command():
    assert commands.parse("احسب ١٠/٢") == ("", "احسب ١٠/٢")


def test_the_rescue_note_says_it_used_a_provider_over_its_limit():
    note = commands.hint_for("rescue")

    assert "فوق حده" in note


def test_the_deep_note_is_short_and_clear():
    assert "الدرجة العميقة" in commands.hint_for("deep")
    assert commands.hint_for("") == ""


def test_the_rescue_tier_is_recognised():
    assert tiers.normalise("rescue") == tiers.RESCUE_TIER


def test_the_rescue_chain_is_the_full_usable_list(monkeypatch):
    from app import model_registry

    fake = [object(), object()]
    monkeypatch.setattr(model_registry, "usable", lambda: fake)

    assert tiers.chain("rescue") == fake


class _Recording:
    def __init__(self):
        self.seen = []

    async def stream(self, messages):
        self.seen.append(messages)
        yield "سطر."


def _client(db_session_factory, monkeypatch):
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

    provider = _Recording()
    monkeypatch.setattr(tool_intent, "handle", _no_tool)
    monkeypatch.setattr(tool_intent, "detect", lambda text: None)
    monkeypatch.setattr(model_registry, "usable", lambda: [SimpleNamespace(key="fake", model="m")])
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
    return client, provider


def test_the_command_is_stripped_before_the_model(db_session_factory, monkeypatch):
    client, provider = _client(db_session_factory, monkeypatch)

    client.post("/api/chat/stream", json={"message": "/deep اشرح الرابطة"})

    user_text = next(item["text"] for item in provider.seen[0] if item.get("role") == "user")
    assert user_text == "اشرح الرابطة"


def test_the_rescue_note_reaches_the_user(db_session_factory, monkeypatch):
    client, provider = _client(db_session_factory, monkeypatch)

    body = client.post("/api/chat/stream", json={"message": "/rescue سؤال"}).text

    assert "فوق حده" in body
