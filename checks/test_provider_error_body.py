"""جسم خطأ من المزوّد مش رد، ومزوّد بيرفض الاسم بيخرج من السلسلة.

١٧ ديسمبر ٢٠٢٦: /api/chat/stream رجّع ٢٠٠ بجسم
{"success":false,"error":{"message":"Invalid model or alias: ..."}}
بدل أي إطار — يعني الطالب بيشوف نص رفض المزوّد أو مفيش حاجة خالص.
"""
import asyncio

import httpx
import pytest

from app import circuit_breaker
from app.brain.client import BrainError, ChatMessage, OpenAIChatClient


def _client(handler) -> OpenAIChatClient:
    transport = httpx.MockTransport(handler)
    return OpenAIChatClient(base_url="https://example.invalid/openai",
                            api_key="test", model="openai-fast",
                            transport=transport)


def test_an_error_body_with_status_200_is_not_returned_as_text():
    def handler(request):
        return httpx.Response(200, json={"success": False,
                                         "error": {"message": "Invalid model or alias"}})

    client = _client(handler)
    with pytest.raises(BrainError):
        asyncio.run(client.complete([ChatMessage(role="user", content="سؤال")]))


def test_a_real_answer_still_comes_back():
    def handler(request):
        return httpx.Response(200, json={"choices": [
            {"message": {"content": "القاهرة"}, "finish_reason": "stop"}]})

    client = _client(handler)
    assert asyncio.run(client.complete([ChatMessage(role="user", content="سؤال")])) == "القاهرة"


def test_a_provider_that_refuses_its_model_is_taken_out_of_the_chain():
    circuit_breaker.reset()
    assert circuit_breaker.record_refusal("pollinations", "openai-fast") is False
    assert circuit_breaker.record_refusal("pollinations", "openai-fast") is True
    assert circuit_breaker.is_open("pollinations", "openai-fast") is True
