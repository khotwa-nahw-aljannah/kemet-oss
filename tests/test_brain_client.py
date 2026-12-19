"""The drafting brain's transport and prompts, with no network and no model.

A fake transport stands in for the provider, so these tests assert the exact
request KEMET would send (endpoint, model, auth header, message roles) and
how each kind of provider answer is read back.
"""

import asyncio
import json

import httpx
import pytest

from app.brain.client import (
    BrainError,
    BrainNotConfigured,
    ChatMessage,
    OpenAIChatClient,
)
from app.brain.prompts import (
    NO_REPLY_MARKER,
    build_messages,
    parse_facts,
)


def client_with(handler, **overrides):
    options = {
        "base_url": "https://api.groq.com/openai/v1/",
        "api_key": "test-key",
        "model": "test-model",
        "timeout_seconds": 5.0,
        "max_tokens": 128,
        "temperature": 0.2,
    }
    options.update(overrides)
    return OpenAIChatClient(
        transport=httpx.MockTransport(handler),
        **options,
    )


def test_request_goes_to_chat_completions_with_bearer_token():
    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["url"] = str(request.url)
        seen["auth"] = request.headers.get("Authorization")
        seen["body"] = request.read().decode("utf-8")
        return httpx.Response(
            200,
            json={
                "choices": [
                    {"message": {"role": "assistant", "content": "أهلاً"}}
                ]
            },
        )

    import asyncio

    reply = asyncio.run(
        client_with(handler).complete(
            [ChatMessage(role="user", content="سلام")]
        )
    )

    assert reply == "أهلاً"
    assert seen["url"] == "https://api.groq.com/openai/v1/chat/completions"
    assert seen["auth"] == "Bearer test-key"
    assert '"model":"test-model"' in seen["body"]
    assert '"max_tokens":128' in seen["body"]


def test_list_shaped_content_is_joined():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "choices": [
                    {
                        "message": {
                            "content": [
                                {"type": "text", "text": "part one "},
                                {"type": "text", "text": "part two"},
                            ]
                        }
                    }
                ]
            },
        )

    import asyncio

    reply = asyncio.run(
        client_with(handler).complete(
            [ChatMessage(role="user", content="hi")]
        )
    )

    assert reply == "part one part two"


def test_provider_error_becomes_brain_error_with_status():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            401,
            json={"error": {"message": "invalid api key"}},
        )

    import asyncio

    with pytest.raises(BrainError) as caught:
        asyncio.run(
            client_with(handler).complete(
                [ChatMessage(role="user", content="hi")]
            )
        )

    assert caught.value.status_code == 401
    assert "invalid api key" in str(caught.value)
    assert "test-key" not in str(caught.value)


def test_timeout_becomes_brain_error():
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("too slow", request=request)

    import asyncio

    with pytest.raises(BrainError):
        asyncio.run(
            client_with(handler).complete(
                [ChatMessage(role="user", content="hi")]
            )
        )


def test_empty_choices_is_an_error_not_an_empty_draft():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"choices": []})

    import asyncio

    with pytest.raises(BrainError):
        asyncio.run(
            client_with(handler).complete(
                [ChatMessage(role="user", content="hi")]
            )
        )


def test_missing_key_is_not_configured():
    with pytest.raises(BrainNotConfigured):
        OpenAIChatClient(
            base_url="https://api.groq.com/openai/v1",
            api_key="",
            model="test-model",
        )


def test_messages_carry_memory_history_and_the_new_message():
    messages = build_messages(
        inbound_text="هتبدأ مذاكرة امتى؟",
        memories=[{"content": "أحمد في ثالثة ثانوي أزهري"}],
        history=[
            {"direction": "inbound", "text": "السلام عليكم"},
            {"direction": "outbound", "text": "وعليكم السلام"},
        ],
        owner_name="أحمد",
    )

    assert messages[0].role == "system"
    assert "أحمد في ثالثة ثانوي أزهري" in messages[0].content
    assert "أحمد" in messages[0].content
    assert [message.role for message in messages[1:]] == [
        "user",
        "assistant",
        "user",
    ]
    assert messages[-1].content.endswith("هتبدأ مذاكرة امتى؟")


def test_instruction_is_appended_for_an_on_demand_draft():
    messages = build_messages(
        inbound_text="ابعتلي الملف",
        instruction="اعتذر بلطف",
    )

    assert "اعتذر بلطف" in messages[-1].content


def test_fact_parsing_drops_the_no_facts_marker_and_chatter():
    facts = parse_facts(
        "- أحمد بيذاكر ثانوية أزهرية\n"
        "[لا شيء]\n"
        "• عنده امتحان يوم الأحد\n"
        "\n"
        "ok\n"
    )

    assert facts == ["أحمد بيذاكر ثانوية أزهرية", "عنده امتحان يوم الأحد"]


def test_no_reply_marker_is_a_constant_used_by_the_service():
    assert NO_REPLY_MARKER.startswith("[")


def test_reasoning_model_gets_low_effort_and_a_retry_on_empty_reply():
    import asyncio
    import json as _json

    seen = []

    def handler(request: httpx.Request) -> httpx.Response:
        body = _json.loads(request.content)
        seen.append(body)
        if len(seen) == 1:
            # The model spent its whole budget thinking.
            return httpx.Response(
                200,
                json={"choices": [{"finish_reason": "length",
                                   "message": {"content": ""}}]},
            )
        return httpx.Response(
            200, json={"choices": [{"message": {"content": "تمام"}}]}
        )

    reply = asyncio.run(
        client_with(handler, model="openai/gpt-oss-120b").complete(
            [ChatMessage(role="user", content="hi")]
        )
    )
    assert reply == "تمام"
    assert seen[0]["reasoning_effort"] == "low"
    assert seen[0]["max_tokens"] == 128
    assert seen[1]["max_tokens"] == 512


def test_unknown_reasoning_option_is_dropped_on_a_400():
    import asyncio
    import json as _json

    seen = []

    def handler(request: httpx.Request) -> httpx.Response:
        body = _json.loads(request.content)
        seen.append(body)
        if "reasoning_effort" in body:
            return httpx.Response(400, text="unknown parameter")
        return httpx.Response(
            200, json={"choices": [{"message": {"content": "ok"}}]}
        )

    reply = asyncio.run(
        client_with(handler, model="x/gpt-oss-20b").complete(
            [ChatMessage(role="user", content="hi")]
        )
    )
    assert reply == "ok"
    assert "reasoning_effort" not in seen[-1]


def test_ordinary_model_never_sends_reasoning_effort():
    import asyncio
    import json as _json

    seen = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(_json.loads(request.content))
        return httpx.Response(
            200, json={"choices": [{"message": {"content": "ok"}}]}
        )

    asyncio.run(
        client_with(handler).complete([ChatMessage(role="user", content="hi")])
    )
    assert "reasoning_effort" not in seen[0]


def test_a_rate_limited_retry_asks_for_fewer_tokens(monkeypatch):
    """A token-metered limit is met by asking for less, not the same again.

    Without the shrink the retry reserves exactly what the refusal was about
    and the burst ends in silence.
    """
    bodies = []

    def handler(request: httpx.Request) -> httpx.Response:
        bodies.append(json.loads(request.read().decode("utf-8")))
        if len(bodies) == 1:
            return httpx.Response(
                429,
                json={"error": {"message": "rate limited, retry after 1s"}},
            )
        return httpx.Response(
            200,
            json={"choices": [{"message": {"role": "assistant", "content": "أهلاً"}}]},
        )

    async def no_wait(_seconds):
        return None

    monkeypatch.setattr("app.brain.client.asyncio.sleep", no_wait)

    client = client_with(handler, max_tokens=700)
    reply = asyncio.run(
        client.complete([ChatMessage(role="user", content="مرحبا")])
    )

    assert reply == "أهلاً"
    assert len(bodies) == 2
    assert bodies[1]["max_tokens"] < bodies[0]["max_tokens"]
    assert bodies[1]["max_tokens"] >= 120


def test_client_stops_trying_a_stream_route_that_is_broken():
    """بعد ما مسار البث يفشل، الطلب اللي بعده بيروح للمسار العادي فورًا."""
    import asyncio

    from app.brain import client as brain_client

    brain_client._STREAM_ROUTE_DEAD.clear()
    calls = []

    def handler(request: httpx.Request) -> httpx.Response:
        payload = json.loads(request.read().decode())
        calls.append("stream" if payload.get("stream") else "plain")
        if payload.get("stream"):
            return httpx.Response(400, json={"success": False, "error": {
                "message": 'Invalid model or alias: "openai/gpt-6-luna:classic".'}})
        return httpx.Response(200, json={"choices": [
            {"message": {"role": "assistant", "content": "إجابة"}}]})

    client = client_with(handler)

    async def ask():
        return "".join([p async for p in
                        client.stream([ChatMessage(role="user", content="س")])])

    assert asyncio.run(ask()) == "إجابة"
    assert calls == ["stream", "plain"]
    assert asyncio.run(ask()) == "إجابة"
    assert calls == ["stream", "plain", "plain"]
    brain_client._STREAM_ROUTE_DEAD.clear()


def test_free_limit_is_waited_out_not_failed(monkeypatch):
    """٤٠٢ «رد واحد كل ٤٥ ثانية» انتظار وإعادة، مش رسالة خطأ للطالب."""
    import asyncio

    calls = {"n": 0}
    slept = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls["n"] += 1
        if calls["n"] == 1:
            return httpx.Response(402, json={"status": 402, "success": False, "error": {
                "code": "FREE_LIMIT",
                "message": "Free limit reached: 1 reply every 45 seconds per network. Retry after 39s"}})
        return httpx.Response(200, json={"choices": [
            {"message": {"role": "assistant", "content": "إجابة"}}]})

    async def no_wait(seconds):
        slept.append(seconds)

    monkeypatch.setattr("app.brain.client.asyncio.sleep", no_wait)
    client = client_with(handler)
    reply = asyncio.run(client.complete([ChatMessage(role="user", content="س")]))
    assert reply == "إجابة"
    assert slept == [40.0]


def test_system_role_refused_is_retried_with_the_text_folded_into_the_user_turn():
    """المزوّد بيرفض أي رسالة system ويرجّع «Invalid model or alias».

    اتقاس على Pollinations ١٦ ديسمبر ٢٠٢٦: نفس الطلب من غير system = ٢٠٠،
    ومعاه system = ٤٠٠. الكلام لازم يوصل كله، فبيتحوّل لأول رسالة مستخدم.
    """
    import asyncio

    from app.brain import client as brain_client

    brain_client._STREAM_ROUTE_DEAD.clear()
    bodies = []

    def handler(request: httpx.Request) -> httpx.Response:
        payload = json.loads(request.read().decode())
        bodies.append(payload)
        if any(m.get("role") == "system" for m in payload["messages"]):
            return httpx.Response(400, json={"success": False, "error": {
                "message": 'Invalid model or alias: "openai/gpt-6-luna:classic".'}})
        return httpx.Response(200, json={"choices": [
            {"message": {"role": "assistant", "content": "إجابة"}}]})

    client = client_with(handler)
    messages = [ChatMessage(role="system", content="انت كيميت"),
                ChatMessage(role="user", content="السؤال")]

    async def collect():
        return "".join([p async for p in client.stream(messages)])

    assert asyncio.run(collect()) == "إجابة"
    last = bodies[-1]
    assert all(m["role"] != "system" for m in last["messages"])
    assert "انت كيميت" in last["messages"][0]["content"]
    assert "السؤال" in last["messages"][0]["content"]
    brain_client._STREAM_ROUTE_DEAD.clear()
