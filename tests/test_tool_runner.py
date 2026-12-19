"""رسائل الخطأ العربية موصولة بمسار الأدوات الحقيقي.

قبل الإصلاح: `kemet_ext.tool_replies` كان موجود ومختبر لوحده، ومفيش مسار
في التطبيق بيستخدمه — فأي استثناء إنجليزي من أداة كان هيوصل للطالب زي ما هو.
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app import tool_runner
from kemet_ext import tool_replies


class FakeBackend:
    def __init__(self, *, fail: Exception | None = None, data=None):
        self.fail = fail
        self.data = data

    def call(self, grant_id, service, action, payload=None):
        if self.fail is not None:
            raise self.fail
        return self.data if self.data is not None else {"ok": True}


def test_a_failing_tool_never_returns_english():
    result = tool_runner.run_tool(
        FakeBackend(fail=RuntimeError("HTTP 500 from upstream provider")),
        grant_id="g1", service="Gmail", action="send", payload={},
    )

    assert result["ok"] is False
    assert tool_replies.has_arabic(result["message"])
    assert tool_replies.leaks_internal(result["message"]) == []
    assert "500" in tool_runner.technical_text(result) or "upstream" in tool_runner.technical_text(result)


def test_a_successful_tool_still_reports_success():
    result = tool_runner.run_tool(
        FakeBackend(data={"messages": []}),
        grant_id="g1", service="Gmail", action="list", payload={},
    )

    assert result["ok"] is True
    assert result["message"] == "تم"


def test_the_student_text_is_always_arabic():
    for kind in tool_replies.FAILURES:
        result = tool_replies.reply(ok=False, kind=kind, service="Gmail")
        assert tool_replies.has_arabic(tool_runner.user_text(result))


def test_the_technical_text_is_kept_out_of_the_student_text():
    result = tool_runner.run_tool(
        FakeBackend(fail=ValueError("token=SECRET-abc123")),
        grant_id="g1", service="Gmail", action="send",
    )

    assert "SECRET-abc123" not in tool_runner.user_text(result)
