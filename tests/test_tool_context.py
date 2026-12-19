import asyncio

import pytest

from app import tool_context, tool_executor


def test_context_is_empty_by_default():
    tool_context.clear()
    assert tool_context.current() == {}


def test_fill_only_adds_missing_keys():
    tool_context.set_current(user_id="u-1", channel="telegram", chat_id="42")
    merged = tool_context.fill({"user_id": "explicit"})
    assert merged["user_id"] == "explicit"
    assert merged["channel"] == "telegram"
    assert merged["chat_id"] == "42"
    tool_context.clear()


def test_remember_tool_uses_context_for_the_user(monkeypatch):
    tool_context.set_current(user_id="ctx-user", channel="web", chat_id="c1")
    captured = {}

    class FakeSession:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return False

    async def fake_remember(session, user_id, fact, **kwargs):
        captured["user_id"] = user_id
        captured["fact"] = fact
        return {"fact": fact, "kind": kwargs.get("kind", "fact")}

    import app.brain.assistant_memory as memory_module
    import app.db as db_module

    monkeypatch.setattr(memory_module, "remember", fake_remember)
    monkeypatch.setattr(db_module, "SessionFactory", lambda: FakeSession())

    result = asyncio.run(tool_executor.TOOLS["memory.remember"].run({"fact": "بيحب القهوة"}))
    assert captured["user_id"] == "ctx-user"
    assert result["saved"] is True
    tool_context.clear()


def test_schedule_tool_refuses_when_context_has_no_user():
    tool_context.clear()
    with pytest.raises(tool_executor.ToolError):
        asyncio.run(tool_executor.TOOLS["assistant.schedule"].run({"action": "list"}))
