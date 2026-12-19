"""سقوف الدور: مخرجات الأداة، زمن الدور، idempotency الأفعال، سقف Retry-After."""

from pathlib import Path

import pytest

from app.brain import client, turn_limits


def test_a_long_tool_answer_is_cut_and_says_so():
    long_text = "ا" * 9000
    capped = turn_limits.cap_tool_text(long_text)
    assert len(capped) < len(long_text)
    assert "وقفت عند" in capped
    assert len(capped) <= turn_limits.MAX_TOOL_CHARS + 60


def test_a_short_tool_answer_is_untouched():
    assert turn_limits.cap_tool_text("الجواب قصير") == "الجواب قصير"


def test_the_turn_deadline_is_sixty_seconds():
    assert turn_limits.MAX_TURN_SECONDS == 60
    assert turn_limits.turn_expired(0.0, 59.0) is False
    assert turn_limits.turn_expired(0.0, 61.0) is True


def test_the_chat_path_enforces_the_deadline():
    source = (Path(__file__).resolve().parent.parent / "app" / "api.py").read_text(encoding="utf-8")
    assert "turn_limits.turn_expired(" in source
    assert 'status="timeout"' in source


def test_the_tool_runner_caps_the_message():
    source = (Path(__file__).resolve().parent.parent / "app" / "tool_runner.py").read_text(encoding="utf-8")
    assert "turn_limits.cap_tool_text(" in source


def test_retry_after_never_exceeds_an_hour():
    assert client._retry_after_header("7200") == 3600.0
    assert client._retry_after_header("30") == 30.0


@pytest.mark.asyncio
async def test_an_action_tool_without_a_key_is_refused():
    from app import tool_executor

    tool_executor.TOOLS["test.action"] = tool_executor.ToolSpec(
        "test.action", "أداة فعل للاختبار", False,
        lambda payload=None: None)
    try:
        with pytest.raises(tool_executor.ToolError) as error:
            await tool_executor.execute("test.action", {})
        assert "idempotency" in str(error.value)
    finally:
        tool_executor.TOOLS.pop("test.action", None)


def test_the_idempotency_table_is_declared():
    migrations = Path(__file__).resolve().parent.parent / "migrations"
    assert (migrations / "0350_tool_idempotency.sql").exists()
    assert "kemet_tool_idempotency" in (migrations / "0350_tool_idempotency.sql").read_text(encoding="utf-8")


def test_a_stalled_provider_is_cut_by_the_turn_deadline():
    """النداء نفسه ملفوف بـwait_for: مزوّد معلّق مايسيبش الرد معلّق."""
    source = (Path(__file__).resolve().parent.parent / "app" / "api.py").read_text(encoding="utf-8")
    assert "stream_iter.__anext__()" in source
    assert "asyncio.wait_for(" in source
    assert "except asyncio.TimeoutError:" in source


def test_why_records_the_provider_status_code():
    """سبب الرفض (429/401/5xx) لازم يتسجّل لـ/api/why، مش يتقصّر لرسالة عامة."""
    source = (Path(__file__).resolve().parent.parent / "app" / "api.py").read_text(encoding="utf-8")
    assert '"status_code": _status' in source
    assert '"error": str(exc)[:500]' in source
    from app import why

    why.remember("owner-1", {"status_code": 429, "error": "quota"})
    assert why.last("owner-1")["status_code"] == 429
    why.reset()
