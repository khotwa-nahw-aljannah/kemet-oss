"""A rate-limited provider hands over; it is not a configuration error."""

import asyncio

import httpx

from app import providers
from app.brain.client import BrainError, ChatMessage


def test_a_429_from_gemini_raises_brain_error_not_provider_not_configured():
    def handler(request):
        return httpx.Response(429, headers={"retry-after": "7"}, json={"error": "quota"})

    provider = providers.GeminiProvider(
        "key", model="gemini-test",
        transport=httpx.MockTransport(handler),
    )

    async def run():
        return [piece async for piece in provider.stream([ChatMessage(role="user", content="س")])]

    try:
        asyncio.run(run())
    except BrainError as exc:
        assert exc.status_code == 429
        assert exc.retry_after == 7.0
    except providers.ProviderNotConfigured:
        raise AssertionError("a 429 must not look like a missing configuration")
    else:
        raise AssertionError("a 429 must raise")
