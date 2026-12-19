"""A rate-limited provider must not hold the reply for ten seconds.

The client used to sleep 10s and ask the same provider again, on the same
turn where a healthy provider was waiting behind it. One greeting measured
11.6s with the model itself answering in 0.5s.
"""

import time

from app.brain import client as client_module
from app.brain.client import BrainError, OpenAIChatClient


async def test_a_rate_limited_provider_gives_up_quickly(monkeypatch):
    subject = OpenAIChatClient(
        base_url="https://example.invalid",
        api_key="k",
        model="m",
        timeout_seconds=5,
        max_tokens=10,
        temperature=0.0,
    )

    async def always_429(payload):
        raise BrainError("429 too many requests, retry after 10",
                         status_code=429)

    monkeypatch.setattr(subject, "_send", always_429)

    started = time.monotonic()
    try:
        await subject.complete([client_module.ChatMessage(role="user", content="هاي")])
    except BrainError:
        pass
    elapsed = time.monotonic() - started

    assert elapsed < 4.0, f"استنى {elapsed:.1f} ثانية على مزوّد قال استنى"
    assert client_module.MAX_RATE_LIMIT_WAIT_SECONDS <= 2.0
