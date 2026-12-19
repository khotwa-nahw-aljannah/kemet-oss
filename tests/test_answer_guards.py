"""حارسا الفتوى والسعر: سطر نظام إجباري قبل الرد في الحالتين."""

import pytest

from app.brain import fatwa_guard, price_guard


def test_a_ruling_word_alone_is_enough():
    assert fatwa_guard.is_ruling_question("الحلفان بالطلاق حرام ولا مكروه؟") is True


def test_a_ruling_word_plus_a_topic_is_enough():
    assert fatwa_guard.is_ruling_question("حكم صلاة الجمعة على المسافر") is True


def test_homework_is_not_a_fatwa():
    assert fatwa_guard.hint_for("واجب المدرسة في الفيزيا صعب") == ""


def test_a_plain_study_question_is_not_a_fatwa():
    assert fatwa_guard.hint_for("اشرحلي الرابطة التساهمية") == ""


def test_the_fatwa_hint_forbids_every_ruling_word():
    hint = fatwa_guard.hint_for("حكم الصلاة وأنا قاعد")

    assert "حلال" in hint and "حرام" in hint and "مكروه" in hint
    assert "دار الإفتاء" in hint


def test_a_price_question_is_detected():
    assert price_guard.is_price_question("سعر اشتراك نتفليكس في مصر كام؟") is True
    assert price_guard.is_price_question("الباقة دي بكام؟") is True


def test_a_normal_question_is_not_a_price_question():
    assert price_guard.hint_for("اشرحلي درس الطاقة") == ""


def test_the_price_hint_forbids_guessing():
    hint = price_guard.hint_for("سعر الاشتراك كام؟")

    assert "مفيش سعر" in hint
    assert "مش عارف السعر دلوقتي" in hint


class _Recording:
    def __init__(self):
        self.seen = []

    async def stream(self, messages):
        self.seen.append(messages)
        yield "سطر."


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

    provider = _Recording()
    monkeypatch.setattr(tool_intent, "handle", _no_tool)
    monkeypatch.setattr(tool_intent, "detect", lambda text: None)
    monkeypatch.setattr(model_registry, "usable", lambda: [SimpleNamespace(key="fake")])
    monkeypatch.setattr(model_registry, "build", lambda entry, credential=None: provider)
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


def test_a_fatwa_question_gets_a_source_not_a_guess(client):
    """السؤال الشرعي مابيوصلش للموديل أصلًا: بوابة الشرع بترد قبله.

    التوقّع القديم كان إن سطر «دار الإفتاء» يوصل للموديل، وده مايحصلش لأن
    البوابة بتقفل السؤال قبل نداء الموديل. الاختبار بيسأل عن اللي الطالب
    بيشوفه فعلًا: مفيش تخمين، وفيه مصدر يروحله.
    """
    response = client.post("/api/chat/stream", json={"message": "الحلفان بالطلاق حرام؟"})
    reply = response.text

    assert "دار الإفتاء" in reply
    assert "حلال" not in reply and "مكروه" not in reply
    assert client.provider.seen == []  # البوابة ردّت قبل الموديل


def test_the_price_hint_reaches_the_model(client):
    client.post("/api/chat/stream", json={"message": "سعر الاشتراك كام؟"})

    systems = [item["text"] for item in client.provider.seen[0] if item.get("role") == "system"]
    assert any("مش عارف السعر" in text for text in systems)


def test_a_plain_question_gets_neither_hint(client):
    client.post("/api/chat/stream", json={"message": "اشرحلي الرابطة التساهمية"})

    systems = " ".join(item["text"] for item in client.provider.seen[0] if item.get("role") == "system")
    assert "دار الإفتاء" not in systems
    assert "مش عارف السعر" not in systems
