"""
The wait has to be visible.

When a turn has already put a line in the chat, the answer replaces that
line on Telegram instead of arriving as a second message. WhatsApp has no
edit, so it stays one line then the final. These tests hold that decision:
the placeholder is edited, not duplicated.
"""

from __future__ import annotations

import pytest

from app.adapters.telegram import TelegramAdapter
from app.outbox_worker import OutboxWorker, _send_text_or_edit


class _Recorder:
    def __init__(self):
        self.sent = []
        self.edited = []

    async def send_text(self, *, recipient_id, text):
        self.sent.append((recipient_id, text))
        return {"accepted": True, "provider_message_id": "new-1"}

    async def edit_text(self, *, recipient_id, message_id, text):
        self.edited.append((recipient_id, message_id, text))
        return {"accepted": True, "provider_message_id": message_id}


class _Response:
    def __init__(self, body, status_code=200):
        self._body = body
        self.status_code = status_code

    def json(self):
        return self._body


class _Client:
    def __init__(self):
        self.calls = []

    async def post(self, url, json, **kwargs):
        self.calls.append((url, json))
        return _Response(
            {"ok": True, "result": {"message_id": json.get("message_id", 77), "chat": {"id": 5}}}
        )


@pytest.mark.asyncio
async def test_the_answer_edits_the_holding_line_instead_of_sending_a_second():
    adapter = _Recorder()

    await _send_text_or_edit(
        adapter, recipient_id="5", text="الجواب", placeholder_message_id="411"
    )

    assert adapter.sent == []
    assert adapter.edited == [("5", "411", "الجواب")]


@pytest.mark.asyncio
async def test_without_a_holding_line_the_answer_is_sent():
    adapter = _Recorder()

    await _send_text_or_edit(
        adapter, recipient_id="5", text="الجواب", placeholder_message_id=None
    )

    assert adapter.edited == []
    assert adapter.sent == [("5", "الجواب")]


@pytest.mark.asyncio
async def test_the_telegram_adapter_edits_by_message_id():
    client = _Client()
    adapter = TelegramAdapter(credential="123:abc", client=client)

    result = await adapter.edit_text(recipient_id="5", message_id="411", text="الجواب")

    url, payload = client.calls[0]
    assert url.endswith("/editMessageText")
    assert payload == {"chat_id": "5", "message_id": 411, "text": "الجواب"}
    assert result["accepted"] is True
    assert result["provider_message_id"] == "411"


@pytest.mark.asyncio
async def test_whatsapp_never_looks_for_a_placeholder():
    # Only Telegram can replace a message. On WhatsApp the turn must not
    # even query for one, so the reply is one line then the final.
    class _Worker(OutboxWorker):
        def __init__(self):
            pass

    placeholder = await _Worker()._turn_placeholder(
        {"provider": "whatsapp", "turn_id": "t1", "id": "o1"}
    )

    assert placeholder is None
