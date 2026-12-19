"""سياق نداء الأداة: مين اللي بيسأل، وعلى أي قناة، وفي أي شات."""

from __future__ import annotations

from contextvars import ContextVar

_CURRENT: ContextVar[dict] = ContextVar("kemet_tool_context", default={})


def set_current(*, user_id: str = "", channel: str = "", chat_id: str = "") -> None:
    _CURRENT.set({"user_id": str(user_id or ""),
                  "channel": str(channel or ""),
                  "chat_id": str(chat_id or "")})


def current() -> dict:
    return dict(_CURRENT.get() or {})


def clear() -> None:
    _CURRENT.set({})


def fill(payload: dict | None) -> dict:
    """بيكمّل الـpayload بالناقص من السياق (user_id/channel/chat_id)."""
    merged = dict(payload or {})
    for key, value in current().items():
        if value and not str(merged.get(key) or "").strip():
            merged[key] = value
    return merged
