"""One capped provider must not be a dead assistant.

The client was built from chain[0] once and reused, so a provider at its daily
cap raised BrainError all the way up and the app answered «مش قادر أجهّز رد
دلوقتي» instead of asking the next provider.
"""

from types import SimpleNamespace

import pytest

from app import model_registry
from app.brain.client import BrainError
from app.brain.drafting import BrainService


class _Client:
    def __init__(self, reply=None, error=None):
        self.reply = reply
        self.error = error
        self.calls = 0

    async def complete(self, messages):
        self.calls += 1
        if self.error is not None:
            raise self.error
        return self.reply


def _service():
    return BrainService(SimpleNamespace(), settings=SimpleNamespace())


async def test_the_second_provider_answers_when_the_first_one_refuses(monkeypatch):
    first = _Client(error=BrainError("The model stayed rate limited."))
    second = _Client(reply="الرد من المزوّد التاني")
    entries = [SimpleNamespace(key="groq"), SimpleNamespace(key="gemini")]

    monkeypatch.setattr(model_registry, "usable", lambda: entries)
    monkeypatch.setattr(model_registry, "build",
                        lambda entry: first if entry.key == "groq" else second)

    reply = await _service()._complete([{"role": "user", "content": "هاي"}])

    assert reply == "الرد من المزوّد التاني"
    assert first.calls == 1 and second.calls == 1


async def test_the_error_names_every_provider_that_refused(monkeypatch):
    entries = [SimpleNamespace(key="groq"), SimpleNamespace(key="gemini")]
    monkeypatch.setattr(model_registry, "usable", lambda: entries)
    monkeypatch.setattr(
        model_registry, "build",
        lambda entry: _Client(error=BrainError("refused")),
    )

    with pytest.raises(BrainError) as caught:
        await _service()._complete([{"role": "user", "content": "هاي"}])

    assert "groq" in str(caught.value) and "gemini" in str(caught.value)


async def test_an_injected_client_is_used_as_is(monkeypatch):
    """الاختبارات بتحقن عميل: مفيش سلسلة ومفيش شبكة."""
    monkeypatch.setattr(model_registry, "usable", lambda: [])
    injected = _Client(reply="من العميل المحقون")
    service = BrainService(SimpleNamespace(), settings=SimpleNamespace(),
                           client=injected)

    assert await service._complete([{"role": "user", "content": "هاي"}]) == "من العميل المحقون"


async def test_a_broken_saved_endpoint_falls_through_to_the_chain(monkeypatch):
    """مفتاح متظبّط في الإعدادات وقع: المساعد يكمل على السلسلة مش يقف."""
    entries = [SimpleNamespace(key="cloudflare")]
    good = _Client(reply="من السلسلة")
    monkeypatch.setattr(model_registry, "usable", lambda: entries)
    monkeypatch.setattr(model_registry, "build", lambda entry: good)

    service = BrainService(
        SimpleNamespace(),
        settings=SimpleNamespace(llm_api_key="sk-test", llm_base_url="https://x",
                                 llm_model="m"),
        client=None,
    )

    async def broken(messages):
        raise BrainError("The model stayed rate limited.")

    service.client = lambda: SimpleNamespace(complete=broken)  # type: ignore[assignment]

    assert await service._complete([{"role": "user", "content": "هاي"}]) == "من السلسلة"


async def test_a_hanging_provider_does_not_eat_the_whole_reply(monkeypatch):
    """مزوّد بيسحب: السلسلة تكمل على اللي بعده بدل ما الرد يعلّق."""
    import asyncio

    class _Slow:
        async def complete(self, messages):
            await asyncio.sleep(30)
            return "متأخر"

    entries = [SimpleNamespace(key="slow"), SimpleNamespace(key="fast")]
    monkeypatch.setattr(model_registry, "usable", lambda: entries)
    monkeypatch.setattr(
        model_registry, "build",
        lambda entry: _Slow() if entry.key == "slow" else _Client(reply="سريع"),
    )

    started = asyncio.get_running_loop().time()
    reply = await _service()._complete([{"role": "user", "content": "هاي"}],
                                       budget_seconds=12)
    elapsed = asyncio.get_running_loop().time() - started

    assert reply == "سريع"
    assert elapsed < 20


async def test_a_probe_account_uses_the_cheap_provider_first(monkeypatch):
    """تحقيق من حساب اختبار ماياخدش من مزوّدات الطالب."""
    from app import probe

    order = []

    def build(entry):
        order.append(entry.key)
        return _Client(reply="رخيص")

    entries = [SimpleNamespace(key="cloudflare"), SimpleNamespace(key="pollinations")]
    monkeypatch.setattr(model_registry, "usable", lambda: entries)
    monkeypatch.setattr(model_registry, "build", build)

    with probe.probe_scope(True):
        reply = await _service()._complete([{"role": "user", "content": "هاي"}])

    assert reply == "رخيص"
    assert order[0] == "pollinations"


async def test_a_probe_can_ask_for_the_real_chain(monkeypatch):
    """القياس على سلسلة الطالب محتاج يفتح العلم صراحةً."""
    from app import probe

    order = []

    def build(entry):
        order.append(entry.key)
        return _Client(reply="من السلسلة")

    entries = [SimpleNamespace(key="cloudflare"), SimpleNamespace(key="pollinations")]
    monkeypatch.setattr(model_registry, "usable", lambda: entries)
    monkeypatch.setattr(model_registry, "build", build)

    with probe.probe_scope(True), probe.real_chain_scope(True):
        await _service()._complete([{"role": "user", "content": "هاي"}])

    assert order[0] == "cloudflare"
