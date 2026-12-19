"""A provider with no key is called with no Authorization header at all."""

import asyncio
import json

import httpx

from app.brain.client import ChatMessage, OpenAIChatClient


def _client(api_key, seen):
    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(dict(request.headers))
        return httpx.Response(200, json={
            "choices": [{"message": {"content": "تمام"}}],
        })

    return OpenAIChatClient(
        base_url="https://example.invalid/v1",
        api_key=api_key,
        model="m",
        transport=httpx.MockTransport(handler),
    )


def test_no_key_means_no_authorization_header():
    seen = []
    reply = asyncio.run(_client("", seen).complete([ChatMessage(role="user", content="قول")]))
    assert reply.strip()
    assert "authorization" not in {k.lower() for k in seen[0]}


def test_a_key_is_sent_when_there_is_one():
    seen = []
    asyncio.run(_client("sk-123", seen).complete([ChatMessage(role="user", content="قول")]))
    assert seen[0].get("authorization") == "Bearer sk-123"
