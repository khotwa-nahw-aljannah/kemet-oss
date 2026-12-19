"""A provider that says its day's allocation is gone is closed, not retried.

١٩ ديسمبر ٢٠٢٦: كلاودفلير كان بيقول إن الـ١٠٠٠٠ نيورون خلصت، وعدّادنا كان
لسه بيقول ١٩١/٤٥٠ — فالسلسلة كانت بترجعله كل سؤال. والرقم الحقيقي بيتحفظ
زي ما هو: بنقفل المزوّد، مش بنزوّر العدّاد.
"""

import inspect
import time

import pytest

from app import model_registry
from app.brain import drafting


def test_a_daily_exhaustion_refusal_closes_the_provider_for_the_day():
    model_registry.block_for_the_day("cloudflare", "you have used up your daily free allocation of 10,000 neurons")
    assert "cloudflare" not in [entry.key for entry in model_registry.usable()]
    entry = next(e for e in model_registry.ENTRIES if e.key == "cloudflare")
    assert entry.blocked_until > time.time()
    # الحالة عالمية في السجل: الاختبار لازم يرجّعها زي ما لقاها.
    entry.blocked_until = 0.0
    entry.blocked_reason = ""


def test_an_ordinary_failure_does_not_close_the_provider():
    entry = next(e for e in model_registry.ENTRIES if e.key == "kilo")
    entry.blocked_until = 0.0
    entry.blocked_reason = ""
    model_registry.record("kilo", False, 500)
    assert "kilo" in [e.key for e in model_registry.usable()]


def test_the_cloudflare_and_groq_words_count_as_the_day_being_gone():
    assert drafting._looks_like_daily_exhaustion(
        "كلاودفلير رفض الطلب: you have used up your daily free allocation of 10,000 neurons")
    assert drafting._looks_like_daily_exhaustion(
        "Rate limit reached for model on requests per day (RPD)")
    assert drafting._looks_like_daily_exhaustion("Free limit reached: 1 reply every 45 seconds")


def test_a_plain_429_or_a_timeout_is_not_the_day_being_gone():
    assert drafting._looks_like_daily_exhaustion("جيميناي رفض الطلب (HTTP 429).") is False
    assert drafting._looks_like_daily_exhaustion("timeout") is False
    assert drafting._looks_like_daily_exhaustion("") is False


def test_the_chain_closes_the_provider_when_it_says_the_day_is_gone():
    source = inspect.getsource(drafting.BrainService._complete)
    assert "_looks_like_daily_exhaustion(str(exc))" in source
    assert "model_registry.block_for_the_day(entry.key, str(exc))" in source


@pytest.mark.asyncio
async def test_a_cloudflare_quota_refusal_falls_through_to_the_next_provider(
    db_session, monkeypatch
):
    """كلاودفلير خلص نيورون: السلسلة بتكمل، والطالب بياخد إجابة مش رسالة خطأ."""
    from types import SimpleNamespace

    from app.brain import drafting
    from app.brain.client import BrainError, ChatMessage

    quota_body = (
        '{"errors":[{"code":4006,"message":"you have used up your daily free '
        'allocation of 10,000 neurons, please upgrade to Cloudflare\'s Workers '
        'Paid plan if you would like to continue usage."}]}'
    )

    class _QuotaClient:
        async def complete(self, messages):
            raise BrainError("كلاودفلير رفض الطلب: " + quota_body, status_code=200)

    class _GoodClient:
        async def complete(self, messages):
            return "خد الخطوة الأولى: حلّ امتحان واحد بنموذج الإجابة."

    entries = [SimpleNamespace(key="cloudflare"), SimpleNamespace(key="kilo")]
    monkeypatch.setattr(model_registry, "usable", lambda: entries)
    monkeypatch.setattr(
        model_registry, "build",
        lambda entry, credential="prod": (
            _QuotaClient() if entry.key == "cloudflare" else _GoodClient()
        ),
    )

    service = drafting.BrainService(db_session, settings=None)
    answer = await service._complete(
        [ChatMessage(role="user", content="إيه أسرع طريقة أذاكر بيها رياضة؟")],
        budget_seconds=20.0,
    )

    assert "neurons" not in answer.lower()
    assert "workers paid" not in answer.lower()
    assert "الخطوة الأولى" in answer
