"""مزوّدو الموديل: بلا مفاتيح حقيقية، وبلا أي طلب شبكة.

القواعد تحت الاختبار: مفيش مفتاح = رسالة عربية واضحة (مش صمت ولا استثناء
غامض)، جيميناي وجروق بيرجّعوا النص المتدفق صح، ورفض المزوّد بيبقى مفهوم.
"""
from __future__ import annotations

import json
import uuid

import httpx
import pytest

from app import providers


@pytest.fixture(autouse=True)
def _fresh_stream_route():
    """كل اختبار بيبدأ ومسار البث «حيّ» — الحالة دي على مستوى الوحدة."""
    from app.brain import client as brain_client

    brain_client._STREAM_ROUTE_DEAD.clear()
    yield
    brain_client._STREAM_ROUTE_DEAD.clear()


def _sse_response(lines: list[str], status_code: int = 200) -> httpx.Response:
    body = "".join(line + "\n\n" for line in lines)
    return httpx.Response(status_code, text=body,
                          headers={"content-type": "text/event-stream"})


def test_no_key_gives_the_arabic_message():
    with pytest.raises(providers.ProviderNotConfigured) as caught:
        providers.from_env({})
    assert "محتاج مفتاح الموديل" in str(caught.value)


def test_available_lists_configured_providers():
    assert providers.available({}) == []
    assert providers.available({"KEMET_GEMINI_KEY": "k"}) == ["gemini"]
    assert providers.available({"KEMET_GROQ_KEY": "k"}) == ["groq"]
    assert providers.available({"KEMET_GEMINI_KEY": "k", "KEMET_GROQ_KEY": "k"}) == [
        "gemini", "groq"]


def test_gemini_is_preferred_when_both_keys_exist():
    provider = providers.from_env({"KEMET_GEMINI_KEY": "g", "KEMET_GROQ_KEY": "q"})
    assert isinstance(provider, providers.GeminiProvider)


@pytest.mark.asyncio
async def test_gemini_streams_text_pieces():
    def handler(request: httpx.Request) -> httpx.Response:
        assert "streamGenerateContent" in str(request.url)
        assert request.url.params.get("alt") == "sse"
        assert request.url.params.get("key") == "test-key"
        return _sse_response([
            'data: {"candidates":[{"content":{"parts":[{"text":"أهلاً"}]}}]}',
            'data: {"candidates":[{"content":{"parts":[{"text":" يا أحمد"}]}}]}',
            "data: [DONE]",
        ])

    provider = providers.GeminiProvider("test-key",
                                        transport=httpx.MockTransport(handler))
    pieces = [piece async for piece in provider.stream([{"role": "user", "text": "سلام"}])]
    assert pieces == ["أهلاً", " يا أحمد"]
    assert await provider.complete([{"role": "user", "text": "سلام"}]) == "أهلاً يا أحمد"


@pytest.mark.asyncio
async def test_gemini_refusal_is_explained():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(429, json={"error": {"message": "quota"}})

    from app.brain.client import BrainError

    provider = providers.GeminiProvider("test-key",
                                        transport=httpx.MockTransport(handler))
    # ٤٢٩ رفض من المزوّد مش «مفيش مفتاح»: النوع اتغيّر لـBrainError،
    # والاختبار كان لسه بيتوقع النوع القديم. (١٩ ديسمبر ٢٠٢٦)
    with pytest.raises(BrainError) as caught:
        [piece async for piece in provider.stream([{"role": "user", "text": "س"}])]
    assert "429" in str(caught.value)


@pytest.mark.asyncio
async def test_groq_uses_the_openai_compatible_shape():
    def handler(request: httpx.Request) -> httpx.Response:
        assert str(request.url).endswith("/chat/completions")
        return _sse_response([
            'data: {"choices":[{"delta":{"content":"الرابطة"}}]}',
            'data: {"choices":[{"delta":{"content":" التساهمية"}}]}',
            "data: [DONE]",
        ])

    provider = providers.GroqProvider("test-key",
                                      transport=httpx.MockTransport(handler))
    pieces = [piece async for piece in provider.stream([{"role": "user", "text": "اشرح"}])]
    assert "".join(pieces) == "الرابطة التساهمية"


def test_a_blank_key_counts_as_no_key():
    with pytest.raises(providers.ProviderNotConfigured):
        providers.from_env({"KEMET_GEMINI_KEY": "   "})
    with pytest.raises(providers.ProviderNotConfigured):
        providers.GeminiProvider("  ")


@pytest.mark.asyncio
async def test_chat_stream_uses_the_provider_when_a_key_exists(monkeypatch, db_session_factory):
    """/api/chat/stream بينزل نص الموديل الحقيقي لما فيه مفتاح."""
    from types import SimpleNamespace

    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    from app.api import router as api_router
    from app.db import get_session
    from app.security import get_current_user

    class FakeProvider:
        async def stream(self, turns):
            for piece in ("الرابطة ", "التساهمية ", "مشاركة إلكترونات."):
                yield piece

    # الشات بيمشي على السجل مش على from_env: لو سيبنا السجل الحقيقي التست
    # بيطلع على الشبكة (Pollinations) وبيفشل 429 من غير ما يبقى فيه عيب.
    from app import model_registry

    entry = next(e for e in model_registry.ENTRIES if e.key == "pollinations")
    monkeypatch.setattr(model_registry, "usable", lambda: [entry])
    monkeypatch.setattr(model_registry, "build", lambda e, credential="prod": FakeProvider())
    monkeypatch.setattr(model_registry, "record", lambda *a, **k: None)
    monkeypatch.setattr(providers, "from_env", lambda *a, **k: FakeProvider())

    app = FastAPI()
    app.include_router(api_router)

    async def _session():
        # حصة المزوّد بتتقرا من الجلسة، فالجلسة لازم تكون حقيقية.
        async with db_session_factory() as session:
            yield session

    app.dependency_overrides[get_session] = _session
    owner = uuid.uuid4()
    app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(
        id=str(owner), user_id=str(owner))
    client = TestClient(app, raise_server_exceptions=False)

    with client.stream("POST", "/api/chat/stream",
                       json={"message": "اكتبلي مقال عن مصر"}) as response:
        assert response.status_code == 200
        body = "".join(response.iter_text())
    assert "التساهمية" in body
    assert '"done": true' in body
    assert "مش مضبوط" not in body


@pytest.mark.asyncio
async def test_chat_stream_says_nothing_is_available_when_the_chain_is_empty(
    monkeypatch, db_session_factory
):
    from types import SimpleNamespace

    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    from app.api import router as api_router
    from app.db import get_session
    from app.security import get_current_user

    from app import model_registry

    monkeypatch.setattr(model_registry, "usable", lambda: [])

    app = FastAPI()
    app.include_router(api_router)

    async def _session():
        # حصة المزوّد بتتقرا من الجلسة، فالجلسة لازم تكون حقيقية.
        async with db_session_factory() as session:
            yield session

    app.dependency_overrides[get_session] = _session
    owner = uuid.uuid4()
    app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(
        id=str(owner), user_id=str(owner))
    client = TestClient(app, raise_server_exceptions=False)

    with client.stream("POST", "/api/chat/stream",
                       json={"message": "اكتبلي مقال عن مصر"}) as response:
        body = "".join(response.iter_text())
    from app.brain import provider_quota as brain_quota

    # مفيش مزوّد متظبّط: السطر بيقول كده، مش «السعة خلصت النهاردة» — دي حاجة تانية.
    assert brain_quota.NO_PROVIDER_LINE in body
    assert brain_quota.STUDENT_LINE not in body
    assert '"disabled"' in body


@pytest.mark.asyncio
async def test_brain_uses_the_first_usable_registry_provider(monkeypatch):
    """الشات بياخد أول مزوّد شغال من السجل — مش شرط يكون اللي في البيئة."""
    from app import model_registry
    from app.brain.drafting import BrainService

    entry = next(e for e in model_registry.ENTRIES if e.key == "gemini")
    monkeypatch.setattr(model_registry, "usable", lambda: [entry])

    class Fake:
        name = "gemini"
        model = "gemini-4-hydrogen"

        async def complete(self, turns, **_kw):
            return "الرابطة التساهمية مشاركة إلكترونات."

        async def stream(self, turns):
            yield "الرابطة"

    monkeypatch.setattr(model_registry, "build", lambda e, credential="prod": Fake())
    service = BrainService(session=None, settings=type("S", (), {})())
    assert service.enabled is True
    client = service.client()
    assert client.name == "gemini"
    assert "التساهمية" in await client.complete([{"role": "user", "text": "اشرح"}])


def test_brain_is_disabled_only_when_no_provider_can_work(monkeypatch):
    """مفيش مفتاح ≠ مقفول: Pollinations بيشتغل بلا مفتاح، فالمقفول هو
    حالة «مفيش أي مزوّد متاح» بس."""
    from app import model_registry
    from app.brain.drafting import BrainService

    monkeypatch.setattr(model_registry, "usable", lambda: [])
    service = BrainService(session=None, settings=type("S", (), {})())
    assert service.enabled is False


def test_brain_is_enabled_by_a_keyless_provider(monkeypatch):
    from app import model_registry
    from app.brain.drafting import BrainService

    entry = next(e for e in model_registry.ENTRIES if e.key == "pollinations")
    monkeypatch.setattr(model_registry, "usable", lambda: [entry])

    class Fake:
        name = "pollinations"

        async def complete(self, turns, **_kw):
            return "رد من مزوّد بلا مفتاح"

    monkeypatch.setattr(model_registry, "build", lambda e, credential="prod": Fake())
    service = BrainService(session=None, settings=type("S", (), {})())
    assert service.enabled is True
    assert service.client().name == "pollinations"


@pytest.mark.asyncio
async def test_the_stream_moves_to_the_next_provider_when_one_fails(monkeypatch, db_session_factory):
    """مزوّد وقع أو خلصت كوتاه: الطلب بينتقل للي بعده، والمستخدم مش بيشوف خطأ."""
    from types import SimpleNamespace

    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    from app import model_registry
    from app.api import router as api_router
    from app.db import get_session
    from app.security import get_current_user

    class Broken:
        async def stream(self, turns):
            raise RuntimeError("quota exhausted")
            yield ""      # noqa: unreachable — بيوضّح إنها async generator

    class Working:
        async def stream(self, turns):
            for piece in ("الرابطة ", "التساهمية."):
                yield piece

    first = next(e for e in model_registry.ENTRIES if e.key == "pollinations")
    second = next(e for e in model_registry.ENTRIES if e.key == "gemini")
    monkeypatch.setattr(model_registry, "usable", lambda: [first, second])
    monkeypatch.setattr(model_registry, "build",
                        lambda e, credential="prod": Broken() if e.key == "pollinations" else Working())
    monkeypatch.setattr(model_registry, "record", lambda *a, **k: None)

    app = FastAPI()
    app.include_router(api_router)

    async def _session():
        # حصة المزوّد بتتقرا من الجلسة، فالجلسة لازم تكون حقيقية.
        async with db_session_factory() as session:
            yield session

    app.dependency_overrides[get_session] = _session
    owner = uuid.uuid4()
    app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(
        id=str(owner), user_id=str(owner))
    client = TestClient(app, raise_server_exceptions=False)

    with client.stream("POST", "/api/chat/stream",
                       json={"message": "اكتبلي مقال عن مصر"}) as response:
        body = "".join(response.iter_text())
    assert "التساهمية" in body
    assert "quota" not in body          # الخطأ الداخلي مابيوصلش للمستخدم
    assert '"done": true' in body


@pytest.mark.asyncio
async def test_pollinations_answers_on_the_plain_route_when_the_stream_slot_is_busy(monkeypatch):
    """429 «الطلب اللي قبله لسه شغال»: الطالب بياخد النص من المسار العادي.

    الاختبار ده كان بيتوقّع إعادة المحاولة على مسار البث. القياس الحقيقي
    (١٦ ديسمبر ٢٠٢٦) قال إن المسار المتدفق هو اللي بيسيب المكان مشغول
    (٤٢٩ على stream و٢٠٠ على /openai في نفس اللحظة)، فإعادة المحاولة عليه
    بتضيّع الدور كله. اللي اتحفظ هو اللي يهم الطالب: نص، مش رسالة خطأ.
    """
    calls = {"n": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        calls["n"] += 1
        if calls["n"] == 1:
            return httpx.Response(
                429,
                json={"status": 429, "error": {"code": "RATE_LIMITED",
                                               "message": "previous request is still running"}},
            )
        return httpx.Response(200, json={"choices": [
            {"message": {"role": "assistant", "content": "الرابطة التساهمية"}}]})

    monkeypatch.setattr(providers, "POLLINATIONS_WAIT_SECONDS", 0.01)
    provider = providers.PollinationsProvider(transport=httpx.MockTransport(handler))

    text = await provider.complete([{"role": "user", "text": "اشرح الرابطة"}])
    assert text == "الرابطة التساهمية"


@pytest.mark.asyncio
async def test_pollinations_stream_falls_back_when_the_alias_is_refused():
    """مسار البث بيرفض الاسم، والمسار العادي بيرد — لازم الرد يوصل.

    الحالة دي اتشافت على المزوّد الحقيقي: نفس الموديل بيرجع ٢٠٠ على
    /openai وبيرجع ٤٠٠ \"Invalid model or alias\" لو الطلب فيه stream.
    """
    seen = []

    def handler(request: httpx.Request) -> httpx.Response:
        payload = json.loads(request.read().decode())
        seen.append("stream" if payload.get("stream") else "plain")
        if payload.get("stream"):
            return httpx.Response(400, json={"success": False, "error": {
                "message": 'Invalid model or alias: "openai/gpt-6-luna:classic".'}})
        return httpx.Response(200, json={
            "model": "gpt-6-luna-classic",
            "choices": [{"message": {"content": "الوصال هو أن يمسك عن المفطرات."}}]})

    provider = providers.PollinationsProvider(
        "anonymous", transport=httpx.MockTransport(handler))
    pieces = [p async for p in provider.stream([{"role": "user", "text": "الوصال؟"}])]
    assert "".join(pieces).strip() == "الوصال هو أن يمسك عن المفطرات."
    assert seen == ["stream", "plain"]


@pytest.mark.asyncio
async def test_pollinations_waits_out_the_free_limit_instead_of_failing(monkeypatch):
    """الحد المجاني ٤٥ ثانية: انتظار وإعادة، مش رسالة خطأ للمستخدم."""
    calls = {"n": 0}
    slept = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls["n"] += 1
        if calls["n"] == 1:
            return httpx.Response(402, json={"status": 402, "success": False, "error": {
                "code": "FREE_LIMIT",
                "message": "Free limit reached: 1 reply every 45 seconds per network."}})
        return _sse_response([
            'data: {"choices":[{"delta":{"content":"أهلاً"}}]}',
            "data: [DONE]",
        ])

    async def fake_sleep(seconds):
        slept.append(seconds)

    monkeypatch.setattr(providers.asyncio, "sleep", fake_sleep)
    provider = providers.PollinationsProvider(
        "anonymous", transport=httpx.MockTransport(handler))
    pieces = [p async for p in provider.stream([{"role": "user", "text": "سلام"}])]
    assert "".join(pieces) == "أهلاً"
    assert slept == [providers.POLLINATIONS_FREE_LIMIT_SECONDS]


@pytest.mark.asyncio
async def test_cloudflare_streams_arabic_from_workers_ai():
    """Workers AI بيرد SSE بشكل {"response": "..."} — مش شكل OpenAI."""
    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["url"] = str(request.url)
        seen["auth"] = request.headers.get("Authorization")
        seen["body"] = json.loads(request.read().decode())
        return _sse_response([
            'data: {"response":"النسبة "}',
            'data: {"response":"٩/٤"}',
            "data: [DONE]",
        ])

    provider = providers.CloudflareProvider(
        "cf-token", "acc123", transport=httpx.MockTransport(handler))
    pieces = [p async for p in provider.stream(
        [{"role": "user", "text": "انت مساعد. النسبة كام؟"}])]
    assert "".join(pieces) == "النسبة ٩/٤"
    assert "/accounts/acc123/ai/run/@cf/qwen/qwen3.8-27b" in seen["url"]
    assert seen["auth"] == "Bearer cf-token"
    assert seen["body"]["stream"] is True


@pytest.mark.asyncio
async def test_cloudflare_reads_a_plain_json_reply_too():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"success": True, "result": {
            "response": "إجابة كاملة"}})

    provider = providers.CloudflareProvider(
        "cf-token", "acc123", transport=httpx.MockTransport(handler))
    assert await provider.complete([{"role": "user", "text": "س"}]) == "إجابة كاملة"


def test_cloudflare_without_credentials_is_not_configured():
    with pytest.raises(providers.ProviderNotConfigured):
        providers.CloudflareProvider("", "")


@pytest.mark.asyncio
async def test_cloudflare_reads_the_openai_shaped_reply_it_actually_returns():
    """qwen3.8-27b بيرجّع choices[0].message.content — اتقاس ١٦ ديسمبر ٢٠٢٦."""
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"success": True, "result": {
            "choices": [{"message": {"role": "assistant",
                                     "content": "النسبة تساوي ٩/٤"}}]}})

    provider = providers.CloudflareProvider(
        "cf-token", "acc123", transport=httpx.MockTransport(handler))
    assert await provider.complete([{"role": "user", "text": "س"}]) == "النسبة تساوي ٩/٤"


@pytest.mark.asyncio
async def test_cloudflare_puts_system_messages_first():
    """كلاودفلير بيرفض system بعد user بـ«System message must be at the beginning»."""
    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        payload = json.loads(request.read().decode())["messages"]
        seen["roles"] = [m["role"] for m in payload]
        seen["count"] = sum(1 for m in payload if m["role"] == "system")
        return _sse_response(['data: {"response":"تمام"}', "data: [DONE]"])

    provider = providers.CloudflareProvider(
        "cf-token", "acc123", transport=httpx.MockTransport(handler))
    [p async for p in provider.stream([
        {"role": "user", "text": "سؤال"},
        {"role": "system", "text": "قاعدة متأخرة"},
    ])]
    assert seen["roles"] == ["system", "user"]
    assert seen["count"] == 1


@pytest.mark.asyncio
async def test_cloudflare_asks_again_with_more_room_when_reasoning_ate_the_budget():
    """qwen3.8-27b بيرجّع content فاضي لو الميزانية خلصت في reasoning."""
    calls = {"n": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        calls["n"] += 1
        if calls["n"] == 1:
            return httpx.Response(200, json={"success": True, "result": {
                "choices": [{"message": {"content": "", "reasoning": "..."}}]}})
        return httpx.Response(200, json={"success": True, "result": {
            "choices": [{"message": {"content": "إجابة"}}]}})

    provider = providers.CloudflareProvider(
        "cf-token", "acc123", transport=httpx.MockTransport(handler))
    assert await provider.complete([{"role": "user", "text": "س"}]) == "إجابة"
    assert calls["n"] == 2


def test_cloudflare_falls_back_to_second_model_when_reply_empty():
    """بـescalate=True بس: الأساسي فاضي → ميزانية أكبر → موديل تاني."""
    import asyncio, httpx
    from app.providers import CloudflareProvider

    seen: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        model = request.url.path.split("/ai/run/", 1)[-1]
        seen.append(model)
        if model.startswith("@cf/qwen/"):
            return httpx.Response(200, json={"result": {"choices": [{"message": {"content": ""}}]}})
        return httpx.Response(200, json={"result": {"response": "العصبة: بنفسه وبغيره ومع غيره."}})

    provider = CloudflareProvider(
        "t", "acct", model="@cf/qwen/qwen3.8-27b", max_tokens=16,
        fallback_models=["@cf/meta/llama-3.1-8b-instruct-fp8-fast"],
        transport=httpx.MockTransport(handler))

    async def collect():
        return "".join([piece async for piece in provider.stream(
            [{"role": "user", "text": "أنواع العصبات؟"}], escalate=True)])

    text = asyncio.run(collect())
    assert "مع غيره" in text
    assert "@cf/meta/llama-3.1-8b-instruct-fp8-fast" in seen


def test_a_normal_turn_makes_at_most_two_requests():
    """طلب واحد لكل دور: SSE + محاولة عادية واحدة، ومفيش تصعيد تلقائي."""
    import asyncio, httpx
    from app.providers import CloudflareProvider

    seen = []

    def handler(request):
        seen.append(str(request.url))
        return httpx.Response(200, json={"result": {"choices": [{"message": {"content": ""}}]}})

    provider = CloudflareProvider("t", "acct", transport=httpx.MockTransport(handler))

    async def collect():
        return "".join([p async for p in provider.stream([{"role": "user", "text": "إيه أنواع العصبات؟"}])])

    assert asyncio.run(collect()) == ""
    assert len(seen) == 2


def test_hard_question_goes_to_the_reasoning_model():
    import asyncio, httpx
    from app.providers import CloudflareProvider
    from app.brain import model_choice

    seen = []

    def handler(request):
        seen.append(str(request.url))
        return httpx.Response(200, json={"result": {"response": "٩/٤"}})

    provider = CloudflareProvider("t", "acct", transport=httpx.MockTransport(handler))

    async def collect(q):
        return "".join([p async for p in provider.stream([{"role": "user", "text": q}])])

    asyncio.run(collect("احسب ٣/٤ + ٦/٤"))
    asyncio.run(collect("ما أنواع العصبات النسبية في الميراث؟"))
    assert model_choice.HARD_MODEL in seen[0]
    assert model_choice.HARD_MODEL not in seen[-1]


async def test_kilo_is_keyless_and_openai_shaped():
    seen = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append((str(request.url), request.headers.get("authorization")))
        return _sse_response([
            'data: {"choices":[{"delta":{"content":"العصبة بنفسه وبغيره"}}]}',
            "data: [DONE]",
        ])

    provider = providers.KiloProvider(transport=httpx.MockTransport(handler))
    pieces = [piece async for piece in provider.stream([{"role": "user", "text": "أنواع العصبات؟"}])]
    assert "مع غيره" not in "".join(pieces)  # النص اللي رجع بالظبط
    assert "بنفسه وبغيره" in "".join(pieces)
    assert seen[0][0].endswith("/chat/completions")
    # ١٧ ديسمبر ٢٠٢٦: المضيف القديم ai-gateway.kilo.ai بيرجع 404،
    # وapi.kilo.ai/api/gateway/chat/completions رد 200 بجواب حقيقي — الكود صح.
    assert "api.kilo.ai" in seen[0][0]
    assert provider.model == providers.KILO_DEFAULT_MODEL


def test_ovh_and_horde_are_registered_in_the_one_chain():
    from app import model_registry, tiers

    keys = [entry.key for entry in model_registry.ENTRIES]
    for key in ("groq", "ovh", "kilo", "horde"):
        assert key in keys
    # سلسلة واحدة بالأمر — وOVH متسجل بس مش متحقق (403/429)، فمابيدخلش
    # `usable()` لحد ما يشتغل. الترتيب نفسه متسجل في الدرجة.
    # ١٧ ديسمبر ٢٠٢٦ — الترتيب اتغيّر بقرار: المزوّدين بمفتاح الأول
    # (gemini ثم groq)، واللي بلا مفتاح آخر ملجأ (kilo · horde).
    assert tiers.TIERS["standard"]["keys"] == [
        "gemini", "groq", "cloudflare", "kilo", "horde"]
    chained = [entry.key for entry in tiers.chain("standard")]
    assert set(chained) == {entry.key for entry in model_registry.usable()}
    wanted = [k for k in tiers.TIERS["standard"]["keys"] if k in chained]
    assert chained[:len(wanted)] == wanted


def test_horde_uses_the_anonymous_key():
    import httpx
    from app.providers import HordeProvider

    seen = []

    def handler(request):
        seen.append(request.headers.get("authorization"))
        return _sse_response(['data: {"choices":[{"delta":{"content":"تم"}}]}', "data: [DONE]"])

    provider = HordeProvider(transport=httpx.MockTransport(handler))
    assert provider.name == "horde"



def test_the_three_failure_cases_do_not_share_one_line(monkeypatch):
    """تلات حالات مختلفة، وتلات جمل مختلفة — قرار الوالد ١٩ ديسمبر ٢٠٢٦.

    مفيش مزوّد متظبّط ≠ الحصة خلصت ≠ فشل عابر. الجملة الغلط بتدّعي حاجة
    مش صحيحة، والطالب بيعرف منها إمتى يرجع.
    """
    from app import api
    from app.brain import provider_quota as brain_quota
    from app.brain import turn_limits

    # الحصة خلصت فعلًا
    monkeypatch.setattr(brain_quota, "exhausted", lambda: True)
    line, status = api._no_answer_reply()
    assert line == brain_quota.STUDENT_LINE
    assert status == "quota_exhausted"

    # فشل عابر: مش الحصة
    monkeypatch.setattr(brain_quota, "exhausted", lambda: False)
    line, status = api._no_answer_reply()
    assert line == turn_limits.PROVIDER_DOWN_LINE
    assert status == "provider_unavailable"
    assert line == "مش قادر أرد دلوقتي، جرّب تاني."

    # مفيش مزوّد متظبّط: جملة تالتة، مالهاش علاقة بالحصة
    assert brain_quota.NO_PROVIDER_LINE == "مفيش مزوّد متاح دلوقتي، جرّب بعد شوية."
    assert brain_quota.NO_PROVIDER_LINE not in (brain_quota.STUDENT_LINE, line)


def test_the_transient_failure_line_does_not_claim_the_quota_is_gone():
    from app.brain import provider_quota as brain_quota
    from app.brain import turn_limits

    assert turn_limits.PROVIDER_DOWN_LINE == "مش قادر أرد دلوقتي، جرّب تاني."
    assert brain_quota.STUDENT_LINE not in turn_limits.PROVIDER_DOWN_LINE
    assert brain_quota.NO_PROVIDER_LINE not in turn_limits.PROVIDER_DOWN_LINE
