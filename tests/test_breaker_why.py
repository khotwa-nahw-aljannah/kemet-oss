import pytest

"""قاطع الدائرة و/why: المزوّد اللي بيرفض بيتقفل، والمسار العادي مابيتكلمش."""

from app import circuit_breaker, rate_governor, why


def setup_function():
    circuit_breaker.reset()
    why.reset()


def test_three_consecutive_429s_open_the_breaker():
    assert circuit_breaker.record("groq", "m", 429) is False
    assert circuit_breaker.record("groq", "m", 429) is False
    assert circuit_breaker.record("groq", "m", 429) is True
    assert circuit_breaker.is_open("groq", "m") is True


def test_a_500_does_not_open_the_breaker():
    """عطل عابر مش سبب قفل يوم كامل — بس 429."""
    for _ in range(5):
        assert circuit_breaker.record("groq", "m", 500) is False

    assert circuit_breaker.is_open("groq", "m") is False


def test_a_timeout_does_not_open_the_breaker():
    for _ in range(5):
        circuit_breaker.record("groq", "m", None)

    assert circuit_breaker.is_open("groq", "m") is False


def test_retry_after_sets_the_backoff_instead_of_our_guess():
    circuit_breaker.record("groq", "m", 429, retry_after=90, now=1000.0)

    assert circuit_breaker.is_open("groq", "m", now=1050.0) is True
    assert circuit_breaker.backoff_left("groq", "m", now=1050.0) == 40.0
    assert circuit_breaker.is_open("groq", "m", now=1095.0) is False


def test_a_429_without_retry_after_uses_a_short_backoff():
    circuit_breaker.record("groq", "m", 429, now=1000.0)

    assert circuit_breaker.is_open("groq", "m", now=1030.0) is True
    assert circuit_breaker.is_open("groq", "m", now=1070.0) is False


def test_three_429s_close_it_for_the_day():
    for _ in range(3):
        circuit_breaker.record("groq", "m", 429, now=1000.0)

    assert circuit_breaker.is_open("groq", "m", now=1000.0 + 86_400) is True


def test_a_success_resets_the_counter():
    circuit_breaker.record("groq", "m", 429)
    circuit_breaker.record("groq", "m", 429)
    circuit_breaker.record("groq", "m", None)

    # النجاح بيصفّر عدّاد الـ429 — مش «مقفول».
    assert circuit_breaker.snapshot()["groq:m"]["fails"] == 0


def test_breakers_are_per_model():
    for _ in range(3):
        circuit_breaker.record("groq", "a", 429)

    assert circuit_breaker.is_open("groq", "a") is True
    assert circuit_breaker.is_open("groq", "b") is False


def test_the_conservative_profile_is_fifty_a_day():
    assert rate_governor.CONSERVATIVE["rpd"] == 50
    assert rate_governor.CONSERVATIVE["rpm"] == 5
    assert rate_governor.CONSERVATIVE["concurrency"] == 1


def test_why_remembers_the_last_decision_per_user():
    why.remember("u1", {"provider": "groq", "model": "m", "tier": "standard"})

    assert why.last("u1")["provider"] == "groq"
    assert why.last("u2") == {}


async def _make_tables(db_session_factory):
    """جداول العدّاد والسجل — المسار بيكتب فيهم، ومفيش مايجريشن في الاختبار."""
    from sqlalchemy import text

    async with db_session_factory() as session:
        await session.execute(text("""
            CREATE TABLE IF NOT EXISTS public.kemet_user_usage (
                owner_id UUID NOT NULL,
                day DATE NOT NULL DEFAULT CURRENT_DATE,
                used INTEGER NOT NULL DEFAULT 0,
                updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
                PRIMARY KEY (owner_id, day))"""))
        await session.execute(text("""
            CREATE TABLE IF NOT EXISTS public.kemet_reply_attempts (
                owner_id UUID NOT NULL,
                fingerprint TEXT NOT NULL,
                state TEXT NOT NULL,
                reason TEXT NOT NULL DEFAULT '',
                updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
                PRIMARY KEY (owner_id, fingerprint))"""))
        await session.commit()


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

    # سجل المحاولات وشحن التوكنز بيكتبوا في القاعدة من جوه الـstream، وده
    # بيعمل deadlock مع TestClient (الـsession بتاعة الطلب بتتقفل قبل الكتابة).
    # سلوكهم متغطّي في test_reply_attempts وtest_token_budget، فبنسدهم هنا.
    from app import reply_attempts, user_budget

    async def _noop_note(*a, **k):
        return None

    monkeypatch.setattr(reply_attempts, "note", _noop_note)
    monkeypatch.setattr(user_budget, "charge", lambda *a, **k: _noop_note())

    provider = _Recording()
    monkeypatch.setattr(tool_intent, "handle", _no_tool)
    monkeypatch.setattr(tool_intent, "detect", lambda text: None)
    monkeypatch.setattr(model_registry, "usable",
                        lambda: [SimpleNamespace(key="fake", model="m")])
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
    return TestClient(app, raise_server_exceptions=False), provider, owner


@pytest.mark.asyncio
async def test_the_normal_path_carries_no_model_name(db_session_factory, monkeypatch):
    await _make_tables(db_session_factory)
    client, provider, _ = _client(db_session_factory, monkeypatch)

    body = client.post("/api/chat/stream", json={"message": "سؤال عادي"}).text

    assert "fake" not in body
    assert "رد سريع" not in body


@pytest.mark.asyncio
async def test_why_shows_the_last_route(db_session_factory, monkeypatch):
    await _make_tables(db_session_factory)
    client, provider, _ = _client(db_session_factory, monkeypatch)
    client.post("/api/chat/stream", json={"message": "سؤال عادي"})

    body = client.get("/api/why").json()

    assert body["last"]["provider"] == "fake"
    assert body["last"]["tier"] == "standard"


def test_a_closed_breaker_probes_after_fifteen_minutes():
    for _ in range(3):
        circuit_breaker.record("groq", "m", 429, now=1000.0)

    assert circuit_breaker.should_probe("groq", "m", now=1000.0 + 14 * 60) is False
    assert circuit_breaker.should_probe("groq", "m", now=1000.0 + 16 * 60) is True


def test_a_failed_probe_pushes_the_next_one_to_an_hour():
    for _ in range(3):
        circuit_breaker.record("groq", "m", 429, now=1000.0)
    circuit_breaker.record_probe("groq", "m", ok=False, now=1000.0 + 16 * 60)

    assert circuit_breaker.should_probe("groq", "m", now=1000.0 + 40 * 60) is False
    assert circuit_breaker.should_probe("groq", "m", now=1000.0 + 80 * 60) is True


def test_a_successful_probe_reopens_the_breaker():
    for _ in range(3):
        circuit_breaker.record("groq", "m", 429, now=1000.0)
    circuit_breaker.record_probe("groq", "m", ok=True, now=1000.0 + 16 * 60)

    assert circuit_breaker.is_open("groq", "m", now=1000.0 + 17 * 60) is False
    assert circuit_breaker.snapshot()["groq:m"]["fails"] == 0


def test_no_more_than_three_probes_a_day():
    for _ in range(3):
        circuit_breaker.record("groq", "m", 429, now=1000.0)
    stamp = 1000.0
    for _ in range(3):
        stamp += 5 * 60 * 60
        circuit_breaker.record_probe("groq", "m", ok=False, now=stamp)

    assert circuit_breaker.should_probe("groq", "m", now=stamp + 5 * 60 * 60) is False


@pytest.mark.asyncio
async def test_a_closed_provider_is_probed_before_it_is_skipped(db_session_factory, monkeypatch):
    """المزوّد المقفول بيتعمله probe صغير؛ نجاحه بيرجّعه للخدمة."""
    await _make_tables(db_session_factory)
    client, provider, owner = _client(db_session_factory, monkeypatch)

    for _ in range(3):
        circuit_breaker.record("fake", "m", 429)
    assert circuit_breaker.is_open("fake", "m") is True
    # نخلي الـprobe مستحقة دلوقتي
    circuit_breaker._state[("fake", "m")]["opened_at"] = 0.0

    first = client.post("/api/chat/stream", json={"message": "سؤال بعد القفل"}).text
    # الـprobe نجح ⇒ المزوّد اتفتح، لكن الطلب ده نفسه اتخطّى المزوّد.
    assert circuit_breaker.is_open("fake", "m") is False
    assert circuit_breaker.snapshot()["fake:m"]["fails"] == 0
    assert "تمام." not in first

    # الطلب اللي بعده بيرجع للمزوّد عادي.
    second = client.post("/api/chat/stream", json={"message": "سؤال تاني بعد الفتح"}).text
    assert "سطر." in second
