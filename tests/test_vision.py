"""الرؤية: الصورة نفسها تروح للموديل اللي بيشوف، مش نص مستخرج ولا تخمين.

الحقائق اللي البند ده مبني عليها اتأكدت من صفحات المزوّدين نفسها (١٤ ديسمبر ٢٠٢٦):
Pollinations المجاني نص بس (مفيش إدخال صورة في صفحة الـAPI بتاعته)، وGemini 4
Hydrogen مجاني على الطبقة المجانية وبيقبل `image_url` على نقطة توافق OpenAI.
"""

import base64

import pytest

from app import vision


PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 32


def test_only_supported_types_and_sizes_are_sent():
    images = [
        ("image/png", PNG),
        ("application/pdf", b"%PDF-1.4"),
        ("image/jpeg", b""),
        ("image/png", b"x" * (vision.MAX_IMAGE_BYTES + 1)),
    ]

    kept = vision.usable_images(images)

    assert kept == [("image/png", PNG)]


def test_at_most_three_images():
    images = [("image/png", PNG) for _ in range(6)]

    assert len(vision.usable_images(images)) == vision.MAX_IMAGES


def test_the_message_carries_the_image_as_a_data_url():
    messages = vision.messages_for("وصف الصورة", [("image/png", PNG)])

    content = messages[0].content
    assert content[0] == {"type": "text", "text": "وصف الصورة"}
    assert content[1]["type"] == "image_url"
    url = content[1]["image_url"]["url"]
    assert url.startswith("data:image/png;base64,")
    assert base64.b64decode(url.split(",", 1)[1]) == PNG


def test_no_vision_provider_means_an_honest_note(monkeypatch):
    from app import model_registry

    monkeypatch.setattr(model_registry, "ENTRIES", [])

    assert vision.available_entry() is None
    note = vision.note_for([("image/png", PNG)], None)
    assert "مش هتتبعت" in note


def test_the_provider_is_only_offered_when_its_key_exists(monkeypatch):
    from app import model_registry
    from app.model_registry import Entry

    entry = Entry("gemini", "Gemini", "مجاني", needs_key=True, verified=True,
                  env="KEMET_GEMINI_KEY", base_url="https://example.invalid/v1beta/openai/",
                  model="gemini-4-hydrogen")
    monkeypatch.setattr(model_registry, "ENTRIES", [entry])

    monkeypatch.delenv("KEMET_GEMINI_KEY", raising=False)
    assert vision.available_entry() is None

    monkeypatch.setenv("KEMET_GEMINI_KEY", "k")
    assert vision.available_entry() is entry
    assert vision.note_for([("image/png", PNG)], entry).endswith(").")


@pytest.fixture
def stream_client(db_session_factory, monkeypatch):
    """عميل على الـendpoint الحقيقي، ومعاه مزوّد رؤية وهمي بيسجّل الرسائل."""
    import uuid
    from types import SimpleNamespace

    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    from app import model_registry, tool_intent
    from app.api import router as api_router
    from app.db import get_session
    from app.model_registry import Entry
    from app.security import get_current_user

    seen: list[list] = []

    class _FakeVisionClient:
        async def stream(self, messages):
            seen.append(list(messages))
            for word in "الصورة فيها ورقة مكتوب عليها اسمك.".split(" "):
                yield word + " "

    entry = Entry("gemini", "Gemini", "مجاني", needs_key=True, verified=True,
                  env="KEMET_GEMINI_KEY", base_url="https://example.invalid/v1beta/openai/",
                  model="gemini-4-hydrogen")
    monkeypatch.setattr(model_registry, "ENTRIES", [entry])
    monkeypatch.setenv("KEMET_GEMINI_KEY", "k")
    monkeypatch.setattr(vision, "build_client_for_route", lambda route, **kw: _FakeVisionClient())

    async def _no_tool(text):
        return None

    monkeypatch.setattr(tool_intent, "handle", _no_tool)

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
    client.seen = seen
    client.owner = owner
    return client


def test_the_image_reaches_the_model_through_the_endpoint(stream_client, monkeypatch):
    async def _images(session, owner_id, media_ids):
        return [("image/png", PNG)]

    monkeypatch.setattr("app.api._image_payloads", _images)

    response = stream_client.post("/api/chat/stream",
                                  json={"message": "وصف الصورة", "media_ids": ["x"]})

    assert response.status_code == 200
    assert stream_client.seen, "الموديل مااتناداش"
    content = stream_client.seen[0][0].content
    assert content[0]["type"] == "text"
    assert content[1]["type"] == "image_url"
    assert content[1]["image_url"]["url"].startswith("data:image/png;base64,")
    deltas = "".join(
        __import__("json").loads(line[6:]).get("delta", "")
        for line in response.text.splitlines() if line.startswith("data: {")
    )
    assert "ورقة" in deltas and "اسمك" in deltas
    assert '"vision": true' in response.text


def test_without_a_vision_provider_the_image_is_not_sent(stream_client, monkeypatch):
    from app import model_registry

    monkeypatch.setattr(model_registry, "ENTRIES", [])

    async def _images(session, owner_id, media_ids):
        return [("image/png", PNG)]

    monkeypatch.setattr("app.api._image_payloads", _images)

    response = stream_client.post("/api/chat/stream",
                                  json={"message": "وصف الصورة", "media_ids": ["x"]})

    assert response.status_code == 200
    assert "مش هتتبعت" in response.text
    assert not stream_client.seen, "الصورة اتبعتت لمزوّد مش بيشوف"


async def test_stalled_vision_provider_yields_to_the_next_route(monkeypatch):
    import asyncio
    from types import SimpleNamespace

    routes = [{"entry": SimpleNamespace(key=key), "model": key} for key in ("first", "second")]
    monkeypatch.setattr(vision, "vision_routes", lambda: routes)
    monkeypatch.setattr(vision, "PER_PROVIDER_SECONDS", 0.05)
    class Fake:
        def __init__(self, route):
            self.route = route

        async def stream(self, messages):
            if self.route["model"] == "first":
                await asyncio.sleep(2)
            yield "دائرة حمراء"

    monkeypatch.setattr(vision, "build_client_for_route", Fake)
    result, errors = await asyncio.wait_for(vision.read_text("وصف الصورة", [("image/png", PNG)]), timeout=.5)
    assert result == "دائرة حمراء" and not errors


async def test_incomplete_vision_text_is_not_an_answer(monkeypatch):
    import asyncio
    from types import SimpleNamespace

    monkeypatch.setattr(vision, "vision_routes", lambda: [{"entry": SimpleNamespace(key="mock"), "model": "mock"}])
    monkeypatch.setattr(vision, "PER_PROVIDER_SECONDS", 0.05)
    class Fake:
        async def stream(self, messages):
            yield "الصورة فيها"
            await asyncio.sleep(2)

    monkeypatch.setattr(vision, "build_client_for_route", lambda _: Fake())
    result, errors = await asyncio.wait_for(vision.read_text("وصف الصورة", [("image/png", PNG)]), timeout=.5)
    assert not result and any("timeout" in error for error in errors)


async def test_vision_is_capped_without_a_database_counter(monkeypatch):
    """مسار مافيهوش session (زي /vision/read) مايقراش صور بلا حد."""
    from types import SimpleNamespace

    entry = SimpleNamespace(key="mock")
    monkeypatch.setattr(vision, "vision_routes", lambda: [
        {"entry": entry, "model": "mock", "protocol": "chat"}])
    calls = []

    class Fake:
        async def stream(self, messages):
            calls.append(1)
            yield "دائرة حمراء"

    monkeypatch.setattr(vision, "build_client_for_route", lambda route, **kw: Fake())
    monkeypatch.setenv("KEMET_VISION_DAILY_CAP", "1")
    vision._MEMORY_USED.clear()

    first, errors = await vision.read_text("وصف الصورة", [("image/png", PNG)])
    second, second_errors = await vision.read_text("وصف الصورة", [("image/png", PNG)])

    assert first == "دائرة حمراء" and not errors
    assert not second and any("quota" in error for error in second_errors)
    assert len(calls) == 1, "المزوّد اتنادى تاني بعد ما الحصة خلصت"


async def test_home_chat_reserves_and_then_refuses_the_daily_vision_slot(
        db_session_factory, monkeypatch):
    """الحاجز بيشتغل في مسار الشات نفسه: صف بيتسجل، ولما الحصة تخلص مافيش نداء."""
    import uuid
    from types import SimpleNamespace

    from fastapi import FastAPI
    from httpx import ASGITransport, AsyncClient
    from sqlalchemy import text as sql

    from app import model_registry, tool_intent
    from app.api import router as api_router
    from app.db import get_session
    from app.model_registry import Entry
    from app.security import get_current_user

    seen = []

    class _FakeVisionClient:
        async def stream(self, messages):
            seen.append(list(messages))
            yield "الدائرة حمراء."

    entry = Entry("gemini", "Gemini", "مجاني", needs_key=True, verified=True,
                  env="KEMET_GEMINI_KEY", base_url="https://example.invalid/v1beta/openai/",
                  model="gemini-4-hydrogen")
    monkeypatch.setattr(model_registry, "ENTRIES", [entry])
    monkeypatch.setenv("KEMET_GEMINI_KEY", "k")
    monkeypatch.setattr(vision, "build_client_for_route", lambda route, **kw: _FakeVisionClient())

    async def _no_tool(text):
        return None

    async def _images(session, owner_id, media_ids):
        return [("image/png", PNG)]

    monkeypatch.setattr(tool_intent, "handle", _no_tool)
    monkeypatch.setattr("app.api._image_payloads", _images)

    app = FastAPI()
    app.include_router(api_router)
    owner = uuid.uuid4()

    async def _session():
        async with db_session_factory() as session:
            yield session

    app.dependency_overrides[get_session] = _session
    app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(
        id=str(owner), user_id=str(owner))

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        first = await client.post("/api/chat/stream",
                                  json={"message": "وصف الصورة", "media_ids": ["x"]})
        assert first.status_code == 200
        assert "الدائرة" in first.text and '"vision": true' in first.text
        assert len(seen) == 1

        async with db_session_factory() as session:
            used = (await session.execute(sql(
                "SELECT used FROM public.kemet_provider_usage "
                "WHERE provider = 'vision:gemini' AND day = CURRENT_DATE"
            ))).scalar_one_or_none()
        assert used == 1, "الحاجز مااتسجلش في مسار الشات"

        async with db_session_factory() as session:
            await session.execute(sql(
                "UPDATE public.kemet_provider_usage SET used = 999 "
                "WHERE provider = 'vision:gemini' AND day = CURRENT_DATE"))
            await session.commit()

        second = await client.post("/api/chat/stream",
                                   json={"message": "وصف الصورة", "media_ids": ["x"]})

    assert "حصة قراءة الصور" in second.text
    assert len(seen) == 1, "المزوّد اتنادى والحصة اليومية خلصت"


async def test_probe_accounts_do_not_spend_the_students_vision_slot(db_session_factory):
    """حساب اختبار ما يزوّدش عدّاد قراءة الصور — الحصة للطالب."""
    from sqlalchemy import text as sql

    from app import provider_quota
    from app.model_registry import Entry

    entry = Entry('gemini', 'Gemini', 'مجاني', needs_key=True, verified=True,
                  env='KEMET_GEMINI_KEY',
                  base_url='https://example.invalid/v1beta/openai/',
                  model='gemini-4-hydrogen')

    async with db_session_factory() as session:
        allowed = await provider_quota.reserve_vision(session, entry, skip=True)
        assert allowed is True
        used = (await session.execute(sql(
            "SELECT used FROM public.kemet_provider_usage "
            "WHERE provider = 'vision:gemini' AND day = CURRENT_DATE"
        ))).scalar_one_or_none()
    assert used is None, 'حساب الاختبار زوّد عدّاد الطالب'


async def test_the_vision_cap_defaults_to_forty_a_day(db_session_factory, monkeypatch):
    """السقف الافتراضي ٤٠ قراءة، والعدّاد بيقف عنده."""
    from sqlalchemy import text as sql

    from app import provider_quota
    from app.model_registry import Entry

    monkeypatch.delenv('KEMET_VISION_DAILY_CAP', raising=False)
    assert vision.memory_cap() == 40

    entry = Entry('gemini', 'Gemini', 'مجاني', needs_key=True, verified=True,
                  env='KEMET_GEMINI_KEY',
                  base_url='https://example.invalid/v1beta/openai/',
                  model='gemini-4-hydrogen')
    async with db_session_factory() as session:
        assert await provider_quota.reserve_vision(session, entry) is True
        await session.execute(sql(
            "UPDATE public.kemet_provider_usage SET used = 40 "
            "WHERE provider = 'vision:gemini' AND day = CURRENT_DATE"))
        await session.commit()
        assert await provider_quota.reserve_vision(session, entry) is False


async def test_a_probe_account_does_not_spend_the_students_vision_slot(
        db_session_factory, monkeypatch):
    """حساب QA على example.com بيقرا صور من غير ما ياخد من حصة الطالب."""
    import uuid
    from types import SimpleNamespace

    from fastapi import FastAPI
    from httpx import ASGITransport, AsyncClient
    from sqlalchemy import text as sql

    from app import model_registry, tool_intent
    from app.api import router as api_router
    from app.db import get_session
    from app.model_registry import Entry
    from app.security import get_current_user

    seen = []

    class _FakeVisionClient:
        async def stream(self, messages):
            seen.append(list(messages))
            yield 'الدائرة حمراء.'

    entry = Entry('gemini', 'Gemini', 'مجاني', needs_key=True, verified=True,
                  env='KEMET_GEMINI_KEY', base_url='https://example.invalid/v1beta/openai/',
                  model='gemini-4-hydrogen')
    monkeypatch.setattr(model_registry, 'ENTRIES', [entry])
    monkeypatch.setenv('KEMET_GEMINI_KEY', 'k')
    monkeypatch.setattr(vision, 'build_client_for_route', lambda route, **kw: _FakeVisionClient())

    async def _no_tool(text):
        return None

    async def _images(session, owner_id, media_ids):
        return [('image/png', PNG)]

    monkeypatch.setattr(tool_intent, 'handle', _no_tool)
    monkeypatch.setattr('app.api._image_payloads', _images)

    app = FastAPI()
    app.include_router(api_router)
    owner = uuid.uuid4()

    async def _session():
        async with db_session_factory() as session:
            yield session

    app.dependency_overrides[get_session] = _session
    app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(
        id=str(owner), user_id=str(owner), email=f'qa-{uuid.uuid4().hex}@example.com')

    async with AsyncClient(transport=ASGITransport(app=app), base_url='http://test') as client:
        response = await client.post('/api/chat/stream',
                                     json={'message': 'وصف الصورة', 'media_ids': ['x']})

    assert response.status_code == 200 and seen
    async with db_session_factory() as session:
        used = (await session.execute(sql(
            "SELECT used FROM public.kemet_provider_usage "
            "WHERE provider = 'vision:gemini' AND day = CURRENT_DATE"
        ))).scalar_one_or_none()
    assert used is None, 'حساب الاختبار زوّد عدّاد الطالب'
